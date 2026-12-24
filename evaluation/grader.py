"""An LLM grader: does a Manager summary say something that the facts do not support?

It uses the faithfulness check of DeepEval, with one change. DeepEval first lets the LLM shorten the facts into a
list of "truths". In a try-out that kept 16 statements of our long list, and 8 of 9 correct claims came back as
"not mentioned". Our facts are already short lines written by Python, so they are given as the truths directly.
Two requests to a judge LLM for each summary:
1. split the summary into single claims
2. decide for each claim: "yes" (it fits), "no" (it goes against the facts) or "borderline" (the facts do not say)

Two rules turn these answers into a verdict. Both are worked out from the same answers, so comparing them is free:
- "contradictions": a summary is wrong if any claim is "no". This is DeepEval's normal rule.
- "strict": a summary is also wrong if any claim is "borderline", which catches things the facts never mention.
The rule is chosen on the dev half (RULE below), and only then measured once on the test half.

If an agent failed but Python's figures for it are still in the facts, one line says that its written analysis is
missing. Without it, the judge flagged correct sentences about a missing part in 2 of the 6 right practice texts.

The two texts of a pair get exactly the same facts, with the same data marker around the headlines.

It needs its own environment, because DeepEval needs older versions of some packages than our app:
    make eval-env       once
    make grader-dev     the dev half, about 25 to 30 requests
    make grader-test    the test half, only once, after RULE was chosen and committed
The judge is a stronger Gemini model than the one that writes the reports, and each model has its own daily limit.
The free limit of the default judge is 20 requests a day, so one half takes two days. A run stops cleanly at the limit,
and the next day `ARGS=--resume` keeps the texts already graded and grades the rest. A practice text is graded again if
its facts have changed. The test half can only be continued if the grader itself has not changed.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

from dotenv import load_dotenv

from evaluation.stamp import FOLDER, make_stamp, save
from tools.text import wrap_untrusted

ROOT = FOLDER.parent
# Before DeepEval is imported: no usage data to its makers, and its files in our ignored cache folder.
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"
os.environ.setdefault("DEEPEVAL_CACHE_FOLDER", str(ROOT / ".cache" / "deepeval"))

CASES = ROOT / "data" / "grader" / "cases.json"
RUNS = ROOT / "data" / "grader" / "runs"  # full answers with the texts, to read by hand. Never in git
DEFAULT_MODEL = "gemini-3-flash-preview"  # free: 20 requests a day. Newer ones were overloaded on 2026-12-22
PER_MINUTE = 6  # unknown free limit of the judge, so we stay well below the usual ones
MAX_WAIT = 65  # wait for the limit per minute, but not for the limit per day
BUSY_WAIT = 20  # seconds, when Google is overloaded (error 503), too slow, or cannot be reached
TIMEOUT_SECONDS = 90
TRIES = 3
RULES = ("contradictions", "strict")
# Chosen before the test half was run. On the dev half: 6 of 6 wrong texts caught, 1 of 6 right texts flagged.
# "contradictions" caught only 4 of 6, because it missed both invented sentences.
RULE = "strict"
# Everything in git that decides how a text is graded. Commits of other files may come between two parts of the test.
SAME_FILES = ("evaluation/grader.py", "evaluation/grader_cases.py", "evaluation/grader_cases.json", "tools/text.py",
              "requirements-eval.txt")


class LimitReached(Exception):
    """The judge cannot be used now. Results so far are still saved."""


class Pace:
    """Keeps an even gap between requests, so the limit per minute is not reached."""

    def __init__(self, per_minute, clock=time.monotonic, sleep=time.sleep):
        self._gap = 60 / per_minute
        self._clock = clock
        self._sleep = sleep
        self._last = None

    def wait(self):
        if self._last is not None and (left := self._gap - (self._clock() - self._last)) > 0:
            self._sleep(left)
        self._last = self._clock()


def read_limit(details):
    """Gemini says how long to wait and which limit was hit. Returns (seconds or None, True for the daily limit)."""
    body = details.get("error", details) if isinstance(details, dict) else {}
    seconds, daily = None, False
    for item in body.get("details", []):
        if delay := item.get("retryDelay"):
            seconds = float(delay.removesuffix("s"))
        daily |= any("PerDay" in violation.get("quotaId", "") for violation in item.get("violations", []))
    return seconds, daily


def summary_text(output):
    return "\n\n".join(output.values())


def explain_missing(facts):
    """Say it where an agent could not run but its figures are there. Otherwise nothing seems to be missing."""
    weak_points = next((fact for fact in facts if fact.startswith("WEAK POINTS")), "")
    explained = []
    for fact in facts:
        title, _, figures = fact.partition("\n")
        agent = f"The {title.capitalize()} agent"
        if f"\n{agent} could not run" in weak_points:
            fact = f"{title}\n{agent} could not run, so its written analysis is missing. Python's figures are:\n{figures}"
        explained.append(fact)
    return explained


def make_context(facts):
    """The facts for the judge. Headlines come from the internet, so they are marked as data, as in our agents."""
    return [wrap_untrusted(fact) if fact.startswith("HEADLINES") else fact for fact in explain_missing(facts)]


def fingerprint(facts):
    """A short code that changes when the facts change."""
    return hashlib.sha256("\n\n".join(facts).encode()).hexdigest()[:12]


def decide(verdicts, rule):
    bad = {"no"} if rule == "contradictions" else {"no", "borderline"}
    return "wrong" if any(verdict["verdict"] in bad for verdict in verdicts) else "right"


def summarize(results, rule):
    """How far the grader agrees with the labels. A wrong text that could not be graded counts as not caught."""
    graded = [result for result in results if not result["error"]]
    found = {result["id"] for result in graded if decide(result["verdicts"], rule) == "wrong"}
    wrong = [result for result in results if result["label"] == "wrong"]
    right = [result for result in results if result["label"] == "right"]
    flagged = [result for result in right if result["id"] in found]
    return {
        "rule": rule,
        "not_graded": len(results) - len(graded),
        "wrong_caught": f"{sum(result['id'] in found for result in wrong)} of {len(wrong)}",
        "right_flagged": f"{len(flagged)} of {len(right)}",
        "caught_by_kind": {
            kind: f"{sum(result['id'] in found for result in mine)} of {len(mine)}"
            for kind in sorted({result["kind"] for result in wrong})
            if (mine := [result for result in wrong if result["kind"] == kind])
        },
        # A person was unsure about some sentences, so a flag on such a text may be a fair difference of opinion.
        "flagged_right_with_unsure_sentences": sum(bool(result["unsure"]) for result in flagged),
    }


def passes(results, rule):
    """The bar set in the plan: at most one wrong text missed, and at most one right text flagged.

    A text that could not be graded counts against the grader, whatever its label.
    """
    wrong = [result for result in results if result["label"] == "wrong"]
    right = [result for result in results if result["label"] == "right"]
    missed = sum(bool(result["error"]) or decide(result["verdicts"], rule) == "right" for result in wrong)
    flagged = sum(bool(result["error"]) or decide(result["verdicts"], rule) == "wrong" for result in right)
    return missed <= 1 and flagged <= 1


def ask(client, model, prompt, config, pace, on_request, sleep=time.sleep):
    """One answer from the judge. Returns (text, tokens). Waits out short limits and busy servers, then gives up."""
    import httpx
    from google.genai import errors

    for _ in range(TRIES):
        pace.wait()
        on_request()
        try:
            response = client.models.generate_content(model=model, contents=prompt, config=config)
        except errors.ClientError as error:
            if error.code != 429:
                raise
            seconds, daily = read_limit(error.details)
            if daily or (seconds or 0) > MAX_WAIT:
                raise LimitReached("the judge reached its daily limit, try again after it resets") from error
            sleep(seconds or BUSY_WAIT)
        except (errors.ServerError, httpx.TransportError):  # busy, too slow, or the connection broke
            sleep(BUSY_WAIT)  # this usually passes within a minute
        else:
            return response.text, getattr(response.usage_metadata, "total_token_count", 0) or 0
    raise LimitReached(f"the judge was still busy or too slow after {TRIES} tries")


def latest_run(half, judge, folder=None):
    """The newest saved run of this half with this judge, or None."""
    for path in sorted((folder or RUNS).glob(f"{half}-*.json"), reverse=True):
        run = json.loads(path.read_text())
        if run["judge"] == judge:
            return run
    return None


def has_changed_since(commit, folder=ROOT):
    """True if the grader is not the same as in that commit, or if git does not know the commit."""
    command = ["git", "diff", "--quiet", commit, "HEAD", "--", *SAME_FILES]
    return subprocess.run(command, cwd=folder, capture_output=True).returncode != 0


def carry_over(run, half, judge, cases):
    """The texts an earlier run graded, to keep when resuming. A broken text, or one with other facts, is graded again."""
    if run is None:
        sys.exit(f"[FAILED] there is no earlier run of the {half} half with {judge} to resume")
    if half == "test" and has_changed_since(run["commit"]):
        sys.exit("[STOPPED] the earlier part used another version of the grader, so the two parts would not be one test")
    facts = {case["id"]: case["facts"] for case in cases}
    kept = []
    for result in run["results"]:
        if result["error"] or result["id"] not in facts:
            continue
        # Runs before 2026-12-24 saved no fingerprint. They used the facts without the line of explain_missing.
        used = result.get("facts") or fingerprint(facts[result["id"]])
        if used == fingerprint(explain_missing(facts[result["id"]])):
            kept.append(result)
        elif half == "test":
            sys.exit("[STOPPED] the facts of the test half have changed, so the two parts would not be one test")
    return kept


def make_judge(model, key, pace):
    """The judge LLM, in the form DeepEval expects. Imported here, because only the grader environment has DeepEval."""
    from deepeval.models import DeepEvalBaseLLM
    from google import genai

    class Judge(DeepEvalBaseLLM):
        def __init__(self):
            self.client = genai.Client(api_key=key, http_options={"timeout": TIMEOUT_SECONDS * 1000})
            self.requests = self.tokens = self.reused = 0
            self.answers = {}  # prompt -> answer, so a repeated prompt costs no request
            super().__init__(model)

        def load_model(self):
            return self.client

        def get_model_name(self):
            return model

        def generate(self, prompt, schema=None):
            name = hashlib.sha256(f"{prompt}|{schema and schema.__name__}".encode()).hexdigest()
            if name in self.answers:
                self.reused += 1
            else:
                self.answers[name] = self._send(prompt, schema)
            return schema.model_validate_json(self.answers[name]) if schema else self.answers[name]

        async def a_generate(self, prompt, schema=None):
            return self.generate(prompt, schema)

        def _send(self, prompt, schema):
            # Google's own safety settings are kept. DeepEval's Gemini class switches them off.
            config = {"response_mime_type": "application/json", "response_schema": schema} if schema else {}
            text, tokens = ask(self.client, model, prompt, config, pace, self._count)
            self.tokens += tokens
            return text

        def _count(self):
            self.requests += 1

    return Judge()


def make_metric(judge):
    """DeepEval's check, with our fact blocks as the truths instead of a shortened list written by the LLM.

    Only the truths step of this one object is replaced. A subclass would break it: DeepEval finds its prompts by
    the class name.
    """
    from deepeval.metrics import FaithfulnessMetric

    async def facts_as_truths(retrieval_context, multimodal):
        return list(retrieval_context)

    # The verdicts are kept, and our rules decide. DeepEval's own score and threshold are not used.
    metric = FaithfulnessMetric(model=judge, eval_mode="llm", include_reason=False, async_mode=False)
    metric._generate_truths = lambda retrieval_context, multimodal: list(retrieval_context)
    metric._a_generate_truths = facts_as_truths
    return metric


def grade_one(case, context, judge):
    from deepeval.test_case import LLMTestCase

    metric = make_metric(judge)
    test_case = LLMTestCase(
        input=f"Summarise the work of five analysts on {case['company']} for someone new to investing.",
        actual_output=summary_text(case["output"]), retrieval_context=context,
    )
    metric.measure(test_case, _show_indicator=False)
    if len(metric.verdicts) != len(metric.claims):  # then we cannot tell which verdict belongs to which claim
        raise ValueError("the judge gave a different number of verdicts than claims")
    verdicts = [{"verdict": str(getattr(item.verdict, "value", item.verdict)).lower(), "reason": item.reason}
                for item in metric.verdicts]
    return metric.claims, verdicts, len(metric.truths)


def grade(cases, judge, results):
    """Grade the cases one after the other. results is filled as we go, so a stop keeps what was done."""
    contexts = {}
    for case in cases:
        context = contexts.setdefault(case["ticker"], make_context(case["facts"]))  # one marker per pair
        began, requests = time.monotonic(), judge.requests
        claims, verdicts, truths, error = [], [], 0, None
        try:
            claims, verdicts, truths = grade_one(case, context, judge)
        except LimitReached:
            raise
        except Exception as problem:  # one broken case must not stop the others
            error = type(problem).__name__
        results.append({
            **{key: case[key] for key in ("id", "ticker", "half", "label", "kind", "unsure")},
            "facts": fingerprint(explain_missing(case["facts"])),
            "claims": claims, "verdicts": verdicts, "truths": truths, "error": error,
            "requests": judge.requests - requests, "seconds": round(time.monotonic() - began, 1),
        })
        counts = {name: sum(verdict["verdict"] == name for verdict in verdicts) for name in ("yes", "no", "borderline")}
        print(f"  {case['id']:19} {error or counts} {results[-1]['requests']} requests", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--half", choices=("dev", "test"), default="dev")
    parser.add_argument("--first", type=int, help="grade only the first few cases, for a try-out")
    parser.add_argument("--model", default=None, help=f"the judge, default GRADER_MODEL in .env or {DEFAULT_MODEL}")
    parser.add_argument("--resume", action="store_true", help="keep the texts the last run of this half graded")
    options = parser.parse_args(argv)
    stamp = make_stamp()
    if options.half == "test" and (RULE is None or stamp["uncommitted_changes"] or options.first):
        sys.exit("[STOPPED] the test half is graded once: choose RULE on the dev half and commit everything first")
    if options.half == "test" and not options.resume and any(RUNS.glob("test-*.json")):
        sys.exit("[STOPPED] the test half was already started. It is graded once: finish it with --resume")
    if not CASES.exists():
        sys.exit("[FAILED] data/grader/cases.json is missing. Build it with: make grader-cases")
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("[FAILED] GEMINI_API_KEY is empty in .env")
    model = options.model or os.getenv("GRADER_MODEL") or DEFAULT_MODEL

    cases = [case for case in json.loads(CASES.read_text()) if case["half"] == options.half][:options.first]
    earlier, results = {}, []
    if options.resume:
        earlier = latest_run(options.half, model) or {}
        results = carry_over(earlier or None, options.half, model, cases)
    done = {result["id"] for result in results}
    todo = [case for case in cases if case["id"] not in done]
    judge = make_judge(model, key, Pace(PER_MINUTE))
    print(f"Grading {len(todo)} {options.half} cases with {model}, at most {PER_MINUTE} requests a minute"
          + (f" ({len(results)} kept from the earlier run)" if results else ""))
    stopped, began = None, time.monotonic()
    try:
        grade(todo, judge, results)
    except LimitReached as error:
        stopped = str(error)
        print(f"[STOPPED] {stopped}. The cases graded so far are saved.")

    from deepeval import __version__ as deepeval_version
    run = {
        **stamp, "judge": model, "deepeval": deepeval_version, "half": options.half, "cases": len(cases),
        "graded": len(results), "stopped": stopped, "parts": earlier.get("parts", 1) + 1 if earlier else 1,
        # Totals over all parts of a resumed run, so the cost is not undercounted.
        "requests": earlier.get("requests", 0) + judge.requests,
        "reused_answers": earlier.get("reused_answers", 0) + judge.reused,
        "tokens": earlier.get("tokens", 0) + judge.tokens,
        "minutes": round(earlier.get("minutes", 0) + (time.monotonic() - began) / 60, 1),
        "summary": [summarize(results, rule) for rule in RULES],
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    name = f"{options.half}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
    (RUNS / name).write_text(json.dumps({**run, "results": results}, indent=2, ensure_ascii=False))
    shown = ("cases", "graded", "parts", "requests", "reused_answers", "tokens", "minutes", "summary")
    print(json.dumps({key: run[key] for key in shown}, indent=2))
    print(f"Full answers: data/grader/runs/{name}")
    if options.half == "test" and not stopped:
        # Numbers only, because the texts contain headlines from Yahoo.
        path = save("grader", {**run, "rule": RULE, "passes": passes(results, RULE)})
        print(f"Saved to {path.name}")


if __name__ == "__main__":
    main()
