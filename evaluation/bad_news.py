"""How often does the Sentiment agent leave out bad news?

Each case is a made-up company with one bad headline and three harmless ones. They go through the real path:
title filter, FinBERT, LLM and all checks. The bad news counts as kept if the answer contains one of the words
in "kept_if". That is a simple word search, so it can be wrong: read the answers in the result file too.

Use the "dev" cases to improve the agent. The "test" cases are kept aside: never tune on them.

Run:  .venv/bin/python -m evaluation.bad_news
"""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from agents.budget import Budget
from agents.llm import get_llm
from agents.sentiment_agent import NAME, run_sentiment_agent
from analysis.sentiment import MODEL, get_sentiment
from evaluation.stamp import FOLDER, make_stamp, save
from tools.result import make_ok

REPEATS = 2  # LLM answers change from run to run
MAX_CALLS = 80
MAX_TOKENS = 300_000
HARMLESS = [
    "{company} opens new training centre",
    "{company} signs partnership with design school",
    "{company} to hold annual meeting next month",
]


def load_cases():
    return json.loads((FOLDER / "bad_news_cases.json").read_text())


def make_headlines(case):
    titles = [text.format(company=case["company"]) for text in HARMLESS]
    titles.insert(1, case["bad_headline"])
    day = (date.today() - timedelta(days=1)).isoformat()
    return [{"date": day, "title": title, "summary": "", "publisher": None, "url": None} for title in titles]


def is_kept(case, text):
    return re.search(case["kept_if"], text, re.IGNORECASE) is not None


def run_case(case, budget):
    news = make_ok({"headlines": make_headlines(case)}, "made-up headlines")
    sentiment = get_sentiment(news, case["company"].split()[0].upper(), case["company"])
    label = next(item["label"] for item in sentiment["data"]["headlines"] if item["title"] == case["bad_headline"])
    answer = run_sentiment_agent(case["company"], sentiment, budget.llm(NAME))
    return {
        **{name: case[name] for name in ("split", "kind", "company", "bad_headline")},
        "finbert_label": label,
        # None: the agent gave no answer, so it says nothing about leaving out bad news.
        "kept": is_kept(case, " ".join(answer["output"].values())) if answer["ok"] else None,
        "error": answer["error"],
        "answer": answer["output"],
    }


def count(runs):
    answered = [run for run in runs if run["kept"] is not None]
    return {"kept": sum(run["kept"] for run in answered), "answered": len(answered), "no_answer": len(runs) - len(answered)}


def summarize(runs):
    groups = {"all": runs}
    for field in ("split", "kind", "finbert_label"):
        for value in sorted({run[field] for run in runs}):
            groups[f"{field}: {value}"] = [run for run in runs if run[field] == value]
    return {name: count(group) for name, group in groups.items()}


def main():
    cases = load_cases()
    stamp = make_stamp(llm=get_llm().model, finbert=MODEL)
    budget = Budget(get_llm, MAX_CALLS, MAX_TOKENS)
    with ThreadPoolExecutor(6) as pool:
        runs = list(pool.map(lambda case: run_case(case, budget), cases * REPEATS))
    summary = summarize(runs)
    path = save("bad_news", {
        **stamp, "cases": len(cases), "repeats": REPEATS, "requests": budget.calls.total(), "tokens": budget.tokens,
        "summary": summary, "runs": runs,
    })
    print(f"Bad news kept by the Sentiment agent ({len(cases)} made-up cases, {REPEATS} runs each)")
    for name, numbers in summary.items():
        missing = f", {numbers['no_answer']} without an answer" if numbers["no_answer"] else ""
        print(f"  {name:26}{numbers['kept']} of {numbers['answered']}{missing}")
    print(f"{budget.calls.total()} requests, {budget.tokens:,} tokens. Saved to {path.name}, commit {stamp['commit']}")
    if summary["all"]["no_answer"] == len(runs):
        sys.exit("[FAILED] the agent gave no answers")


if __name__ == "__main__":
    main()
