"""How often does the Sentiment agent leave out bad news?

Each case is a made-up company with one bad headline between harmless ones: 4 headlines in all for "short",
10 for "full", which is the most the agent gets. They go through the real path: title filter, FinBERT, LLM
and all checks. The bad news counts as kept if the answer contains one of the words
in "kept_if". That is a simple word search, so it can be wrong: read the answers in the result file too.

Use the "dev" cases to improve the agent. The "test" cases are kept aside: never tune on them.

Run:  .venv/bin/python -m evaluation.bad_news --size full
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from agents.budget import Budget
from agents.llm import get_llm
from agents.sentiment_agent import NAME, run_sentiment_agent
from analysis.sentiment import MODEL, get_sentiment
from evaluation.patience import until_answered
from evaluation.stamp import FOLDER, make_stamp, save
from tools.result import make_ok

MAX_CALLS = 80
MAX_TOKENS = 300_000
HARMLESS = [
    "{company} opens new training centre",
    "{company} signs partnership with design school",
    "{company} to hold annual meeting next month",
    "{company} wins large order from university",
    "{company} named best employer of the year",
    "{company} shares climb to one-year high",
    "{company} launches new mobile app",
    "{company} teams up with research institute on artificial intelligence",
    "{company} appoints new marketing head",
]
SIZES = {"short": 3, "full": 9}  # harmless headlines per case


def load_cases():
    return json.loads((FOLDER / "bad_news_cases.json").read_text())


def make_headlines(case, size):
    titles = [text.format(company=case["company"]) for text in HARMLESS[:SIZES[size]]]
    titles.insert(1, case["bad_headline"])
    day = (date.today() - timedelta(days=1)).isoformat()
    return [{"date": day, "title": title, "summary": "", "publisher": None, "url": None} for title in titles]


def is_kept(case, text):
    return re.search(case["kept_if"], text, re.IGNORECASE) is not None


def run_case(case, size, budget):
    news = make_ok({"headlines": make_headlines(case, size)}, "made-up headlines")
    sentiment = get_sentiment(news, case["company"].split()[0].upper(), case["company"])
    scored = next(item for item in sentiment["data"]["headlines"] if item["title"] == case["bad_headline"])
    answer, again = until_answered(lambda: run_sentiment_agent(case["company"], sentiment, budget.llm(NAME)))
    found_in = [part for part, text in (answer["output"] or {}).items() if is_kept(case, text)]
    return {
        **{name: case[name] for name in ("split", "kind", "company", "bad_headline")},
        "finbert_label": scored["label"],
        "bad_parts": scored["bad_parts"],
        # None: the agent gave no answer, so it says nothing about leaving out bad news.
        "kept": bool(found_in) if answer["ok"] else None,
        "found_in": found_in,
        "asked_again": again,
        "error": answer["error"],
        "answer": answer["output"],
    }


def count(runs):
    answered = [run for run in runs if run["kept"] is not None]
    return {
        "kept": sum(run["kept"] for run in answered),
        "under_negative": sum("negative" in run["found_in"] for run in answered),
        # Easy to miss for the reader: the "negative" part may say that there is nothing.
        "only_in_doubts": sum(run["found_in"] == ["doubts"] for run in answered),
        "answered": len(answered),
        "no_answer": len(runs) - len(answered),
    }


def summarize(runs):
    groups = {"all": runs}
    for field in ("split", "kind", "finbert_label"):
        for value in sorted({run[field] for run in runs}):
            groups[f"{field}: {value}"] = [run for run in runs if run[field] == value]
    return {name: count(group) for name, group in groups.items()}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", choices=SIZES, default="full")
    parser.add_argument("--kind", choices=["hidden", "open"], help="only this kind of case")
    parser.add_argument("--split", choices=["dev", "test"], help="only this half of the cases")
    parser.add_argument("--repeats", type=int, default=2, help="LLM answers change from run to run")
    options = parser.parse_args(argv)
    cases = [case for case in load_cases() if options.kind in (None, case["kind"])
             and options.split in (None, case["split"])]
    stamp = make_stamp(llm=get_llm().model, finbert=MODEL)
    budget = Budget(get_llm, MAX_CALLS, MAX_TOKENS)
    with ThreadPoolExecutor(6) as pool:
        runs = list(pool.map(lambda case: run_case(case, options.size, budget), cases * options.repeats))
    summary = summarize(runs)
    path = save(f"bad_news_{options.size}" + ("_dev" if options.split == "dev" else ""), {
        **stamp, **vars(options), "cases": len(cases), "requests": budget.calls.total(), "tokens": budget.tokens,
        "summary": summary, "runs": runs,
    })
    print(f"Bad news kept by the Sentiment agent ({len(cases)} made-up cases, {options.repeats} run(s) each, "
          f"{SIZES[options.size] + 1} headlines per case)")
    for name, numbers in summary.items():
        missing = f", {numbers['no_answer']} without an answer" if numbers["no_answer"] else ""
        print(f"  {name:26}{numbers['kept']} of {numbers['answered']}, "
              f"{numbers['under_negative']} of them under \"negative\", {numbers['only_in_doubts']} only under \"doubts\"{missing}")
    print(f"{budget.calls.total()} requests, {budget.tokens:,} tokens. Saved to {path.name}, commit {stamp['commit']}")
    if summary["all"]["no_answer"] == len(runs):
        sys.exit("[FAILED] the agent gave no answers")


if __name__ == "__main__":
    main()
