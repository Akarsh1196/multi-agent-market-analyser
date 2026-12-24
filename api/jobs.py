"""Reports and debates run in the background. Each one keeps its messages, so a browser can listen, leave and come back.

The messages of one report, in this order:
    data      the calculated figures of each agent, with source and time, and the comparison. The texts come later
    agent     one finished agent, six times (the Manager is the last one)
    report    the full report. It is the end
    failed    instead of "report", if something unexpected broke
A debate sends "facts" (the numbered facts), three times "agent" (bull, bear and manager) and "report" or "failed".
The messages are kept in memory: a restart of the server forgets them. api/memory.py keeps a few figures for longer.
"""

import json
import logging
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Lock

from api.limits import REUSE_SECONDS, WAITING, TooMany

RUNNING = 2  # reports at the same time. The next ones wait
KEPT = 50  # reports in memory

log = logging.getLogger(__name__)


class Job:
    def __init__(self, ticker, company, began, kind="report", about=None):
        self.id = secrets.token_urlsafe(16)  # cannot be guessed
        self.ticker = ticker
        self.company = company
        self.kind = kind  # "report" or "debate"
        self.about = about  # a debate is about this finished job
        self.began = began  # seconds, to find out how old it is
        self.started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.messages = []  # (kind, JSON text)
        self.finished = False
        self.is_good = True  # False if it has no summary, so the next visitor gets a new try

    def add(self, kind, content):
        # NaN is not valid JSON and would break the browser, so it must fail here.
        self.messages.append((kind, json.dumps(content, ensure_ascii=False, allow_nan=False)))

    def read_report(self):
        """The full report, or None if it is not finished or failed."""
        kind, text = self.messages[-1] if self.finished else (None, None)
        return json.loads(text) if kind == "report" else None


def describe_data(data):
    return {name: {key: item[key] for key in ("ok", "source", "fetched_at", "data")} for name, item in data.items()}


class Jobs:
    """build(ticker, company, on_data, on_done) makes the report. It is the real team or the replay.

    It calls on_data(data, comparison) once and on_done(result) for each agent.
    argue(report, on_facts, on_done) holds a debate about a finished report.
    """

    def __init__(self, build, mode, limits=None, clock=time.monotonic, remember=None, argue=None, can_argue=lambda about: True):
        self.mode = mode
        self._argue = argue
        self.can_argue = can_argue  # the replay has a saved debate only for some stocks
        self._remember = remember  # called with each finished report. None for the replay: its reports are old
        self._limits = limits  # None for the replay, which costs nothing
        self._clock = clock
        self._build = build
        self._jobs = {}  # id -> Job, the oldest first
        self._lock = Lock()
        self._pool = ThreadPoolExecutor(RUNNING)

    def start(self, ticker, company, user=None):
        """Returns (job, reused). Raises TooMany if a limit is reached."""
        return self._add(Job(ticker, company, self._clock()), user)

    def start_debate(self, about, user=None):
        """The same for a debate about a finished report. Each report gets one debate."""
        return self._add(Job(about.ticker, about.company, self._clock(), "debate", about), user)

    def _add(self, job, user):
        with self._lock:  # check and start in one go, so two requests at the same moment cannot both slip through
            if self._limits:
                if recent := self._find_recent(job):
                    return recent, True
                self._limits.check(user, job.kind)
            if sum(not old.finished for old in self._jobs.values()) >= RUNNING + WAITING:
                raise TooMany("many reports are being written now, try again in a minute", 60, 503)
            if self._limits:
                self._limits.add(user, job.kind)
            finished = [old.id for old in self._jobs.values() if old.finished]
            for old in finished[:max(0, len(self._jobs) + 1 - KEPT)]:
                del self._jobs[old]
            self._jobs[job.id] = job
            self._pool.submit(self._run, job)
        return job, False

    def _find_recent(self, new):
        """A report of the same stock that is running or not older than half an hour, or the debate of the same report."""
        for job in self._jobs.values():
            is_same = job.about is new.about if new.about else (
                job.ticker == new.ticker and self._clock() - job.began < REUSE_SECONDS)
            if job.kind == new.kind and is_same and job.is_good:
                return job
        return None

    def get(self, job_id):
        with self._lock:
            return self._jobs.get(job_id)

    def close(self):
        """The server stops: do not start the waiting reports."""
        self._pool.shutdown(wait=False, cancel_futures=True)

    def _save(self, report):
        if self._remember:
            try:
                self._remember(report)
            except Exception:  # a full disk must not cost the visitor the report
                log.exception("a report could not be remembered")

    def _write(self, job):
        def on_done(result):
            job.add("agent", result)

        if job.kind == "debate":
            return self._argue(job.about.read_report(), lambda facts: job.add("facts", {"facts": facts}), on_done)
        report = self._build(
            job.ticker, job.company,
            lambda data, comparison: job.add("data", {"data": describe_data(data), "comparison": comparison}), on_done)
        self._save(report)  # before the last message, so the website can ask for the history right after it
        return report

    def _run(self, job):
        try:
            report = self._write(job)
            job.is_good = report["manager"]["ok"]
            job.add("report", {**report, "mode": self.mode})
        except Exception as error:  # the browser must always get an end
            log.exception("a %s failed", job.kind)
            job.is_good = False
            job.add("failed", {"error": f"the {job.kind} failed ({type(error).__name__})"})
        finally:
            job.finished = True  # only after the last message, so a listener cannot miss it
