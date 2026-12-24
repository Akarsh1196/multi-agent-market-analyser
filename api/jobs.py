"""Reports run in the background. Each one keeps its messages, so a browser can listen, leave and come back.

The messages of one report, in this order:
    data      the calculated figures of each agent, with source and time, and the comparison. The texts come later
    agent     one finished agent, six times (the Manager is the last one)
    report    the full report. It is the end
    failed    instead of "report", if something unexpected broke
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
    def __init__(self, ticker, company, began):
        self.id = secrets.token_urlsafe(16)  # cannot be guessed
        self.ticker = ticker
        self.company = company
        self.began = began  # seconds, to find out how old it is
        self.started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.messages = []  # (kind, JSON text)
        self.finished = False
        self.is_good = True  # False if it has no summary, so the next visitor gets a new try

    def add(self, kind, content):
        # NaN is not valid JSON and would break the browser, so it must fail here.
        self.messages.append((kind, json.dumps(content, ensure_ascii=False, allow_nan=False)))


def describe_data(data):
    return {name: {key: item[key] for key in ("ok", "source", "fetched_at", "data")} for name, item in data.items()}


class Jobs:
    """build(ticker, company, on_data, on_done) makes the report. It is the real team or the replay.

    It calls on_data(data, comparison) once and on_done(result) for each agent.
    """

    def __init__(self, build, mode, limits=None, clock=time.monotonic, remember=None):
        self.mode = mode
        self._remember = remember  # called with each finished report. None for the replay: its reports are old
        self._limits = limits  # None for the replay, which costs nothing
        self._clock = clock
        self._build = build
        self._jobs = {}  # id -> Job, the oldest first
        self._lock = Lock()
        self._pool = ThreadPoolExecutor(RUNNING)

    def start(self, ticker, company, user=None):
        """Returns (job, reused). Raises TooMany if a limit is reached."""
        with self._lock:  # check and start in one go, so two requests at the same moment cannot both slip through
            if self._limits:
                if recent := self._find_recent(ticker):
                    return recent, True
                self._limits.check(user)
            if sum(not old.finished for old in self._jobs.values()) >= RUNNING + WAITING:
                raise TooMany("many reports are being written now, try again in a minute", 60, 503)
            if self._limits:
                self._limits.add(user)
            job = Job(ticker, company, self._clock())
            finished = [old.id for old in self._jobs.values() if old.finished]
            for old in finished[:max(0, len(self._jobs) + 1 - KEPT)]:
                del self._jobs[old]
            self._jobs[job.id] = job
            self._pool.submit(self._run, job)
        return job, False

    def _find_recent(self, ticker):
        """A report of the same stock that is running or not older than half an hour."""
        for job in self._jobs.values():
            if job.ticker == ticker and job.is_good and self._clock() - job.began < REUSE_SECONDS:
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

    def _run(self, job):
        try:
            report = self._build(
                job.ticker, job.company,
                lambda data, comparison: job.add("data", {"data": describe_data(data), "comparison": comparison}),
                lambda result: job.add("agent", result),
            )
            job.is_good = report["manager"]["ok"]
            self._save(report)  # before the last message, so the website can ask for the history right after it
            job.add("report", {**report, "mode": self.mode})
        except Exception as error:  # the browser must always get an end
            log.exception("a report failed")
            job.is_good = False
            job.add("failed", {"error": f"the report failed ({type(error).__name__})"})
        finally:
            job.finished = True  # only after the last message, so a listener cannot miss it
