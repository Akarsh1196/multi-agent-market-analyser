"""Run full reports on the kept-aside stocks and check them.

The agents already reject figures that are not in the text they were given. So this test uses its own code and
compares every figure with the raw calculated data instead. It can also find mistakes in that text.
It cannot see numbers written as words, or a correct figure that is used for the wrong thing.

To show how far this check can be trusted, we also change every figure on purpose and count how many of these
planted errors it notices. Small whole numbers are often missed, because they match some other number by chance.

Run:  .venv/bin/python -m evaluation.reports
Try it on practice stocks, without touching the real results:  --stocks TCS.NS AAPL
"""

import argparse
import json
import random
import re
import statistics
import sys
import time

from agents import budget
from agents.facts import OPINION, all_text
from agents.llm import get_llm
from agents.manager_agent import DISCLAIMER, build_report
from agents.numbers import without_name
from agents.team import OLD_PRICE_DAYS, OLD_QUARTER_DAYS
from analysis.sentiment import MODEL, ModelMissing, score_texts
from evaluation.page import WORKED
from evaluation.stamp import REPORTS_FOLDER, make_stamp, save
from evaluation.stocks import load_stocks
from tools.news import days_since, newest_age_days
from tools.ticker import validate_ticker

FIGURE = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?:\s*(million|billion|trillion)\b)?", re.IGNORECASE)
SIZES = {"": 1, "million": 1e6, "billion": 1e9, "trillion": 1e12}
# Numbers that belong to the method and not to the stock, such as the 50-day average or the RSI scale.
METHOD = {
    "technical": {0, 14, 30, 50, 60, 70, 100, 200},
    "fundamentals": {0.01, 1, 3, 12},  # "less than 0.01" is how a very small debt is described
    "risk": {0, 1},
    "news": set(),
    "sentiment": {0, 1},
}
KINDS = ("decimals", "whole")
ENDS = (*WORKED, "rejected", "no data", "service problem")
PLANTED_PER_FIGURE = 20
MORE_ADVICE = re.compile(
    r"\b(recommend\w*|target price|outperform\w*|good (?:time|investment)|(?:consider|start|avoid) (?:buying|selling)"
    r"|(?:will|is going to|is likely to) (?:rise|fall|grow|drop|go up|go down))\b", re.IGNORECASE)


def collect_numbers(value):
    """Every number inside the data, also inside texts and dates."""
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [abs(float(value))]
    if isinstance(value, str):
        return [float(number.replace(",", "")) for number in re.findall(r"\d[\d,]*(?:\.\d+)?", value)]
    items = value.values() if isinstance(value, dict) else value
    return [number for item in items for number in collect_numbers(item)]


def old_ages(data):
    """How many days old the prices and company numbers are, if the report warns about it."""
    last_date = next((data[name]["last_date"] for name in ("technical", "risk") if data[name]), None)
    quarter = (data["fundamentals"] or {}).get("latest_quarter")
    ages = ((last_date, OLD_PRICE_DAYS), (quarter, OLD_QUARTER_DAYS))
    return [age for day, limit in ages if day and (age := days_since(day)) > limit]


def known_numbers(name, data):
    """What an agent may say. The Manager may use the numbers of all agents and of the warnings."""
    if name == "manager":
        return [number for other in METHOD for number in known_numbers(other, data)] + old_ages(data)
    known = [*METHOD[name], *collect_numbers(data[name])]
    if name in ("news", "sentiment") and data[name]:
        headlines = data[name]["headlines"]
        known += [newest_age_days(headlines) or 0, *range(len(headlines) + 1)]  # the age, counts, and headline numbers
    return known


def find_figures(text, known):
    """Returns (all figures, the ones that match nothing in the data). Rounding is allowed."""
    figures, unmatched = [], []
    for match in FIGURE.finditer(text):
        plain, size = match[1].replace(",", ""), (match[2] or "").lower()
        rounding = 0.5 * 10 ** -len(plain.partition(".")[2]) + 1e-9
        figures.append(match[0])
        # "2.67 billion" may match 2670000000, or a headline that also says 2.67 billion.
        if not any(abs(number / scale - float(plain)) <= rounding for number in known for scale in {1, SIZES[size]}):
            unmatched.append(match[0])
    return figures, unmatched


def plant_errors(figures, known):
    """Change each figure a few times by up to 30%, and at least by its last digit. Returns (noticed, planted)."""
    chance = random.Random(0)  # always the same changes, so the result can be repeated
    noticed = planted = 0
    for figure in figures:
        plain, *size = figure.replace(",", "").split()
        places = len(plain.partition(".")[2])
        for _ in range(PLANTED_PER_FIGURE):
            changed = plain
            while changed == plain:
                step = chance.choice([-1, 1]) * 10**-places
                changed = f"{abs(float(plain) * chance.uniform(0.7, 1.3) + step):.{places}f}"
            planted += 1
            noticed += bool(find_figures(" ".join([changed, *size]), known)[1])
    return noticed, planted


def check_figures(text, known):
    """The same numbers for figures with decimals and for whole numbers, because the check is weaker for whole ones."""
    figures, unmatched = find_figures(text, known)
    counts = {}
    for kind in KINDS:
        mine = [figure for figure in figures if ("." in figure) == (kind == "decimals")]
        wrong = [figure for figure in unmatched if figure in mine]
        noticed, planted = plant_errors(mine, known)
        counts[kind] = {"figures": len(mine), "matched": len(mine) - len(wrong), "planted": planted, "noticed": noticed}
    return counts, unmatched


def describe_end(result):
    """How one agent's work ended."""
    if result["ok"]:
        if result["lost_calls"]:
            return "after a lost call"
        return "first try" if result["llm_calls"] == 1 else "second try"
    if result["llm_calls"] == 0:
        return "no data"
    return "rejected" if result["error"].startswith("agent failed") else "service problem"


def check_report(report, seconds):
    results = {**report["agents"], "manager": report["manager"]}
    agents = {}
    for name, result in results.items():
        text = all_text(result["output"])
        figures, unmatched = check_figures(without_name(text, report["company"]), known_numbers(name, report["data"]) if result["ok"] else [])
        agents[name] = {
            "end": describe_end(result), "error": result["error"], "lost_calls": result["lost_calls"],
            "figures": figures, "unmatched": unmatched,
            "advice": [match[0].lower() for rule in (OPINION, MORE_ADVICE) for match in rule.finditer(text)],
        }
    return {
        "ticker": report["ticker"], "agents": agents, "disclaimer": report["disclaimer"] == DISCLAIMER,
        "requests": sum(report["llm_calls"].values()), "tokens": report["tokens"], "seconds": round(seconds, 1),
    }


def summarize(reports):
    agents = [agent for report in reports for agent in report["agents"].values()]
    ends = [agent["end"] for agent in agents]
    figures = {kind: {key: sum(agent["figures"][kind][key] for agent in agents)
                      for key in ("figures", "matched", "planted", "noticed")} for kind in KINDS}
    middle = {name: round(statistics.median(report[name] for report in reports), 1)
              for name in ("requests", "tokens", "seconds")}
    return {
        "reports": len(reports),
        "with_summary": sum(report["agents"]["manager"]["end"] in WORKED for report in reports),
        "ends": {end: ends.count(end) for end in ENDS},
        "agents_with_lost_calls": sum(agent["lost_calls"] > 0 for agent in agents),
        "figures": figures,
        "without_advice_words": sum(not any(agent["advice"] for agent in report["agents"].values()) for report in reports),
        "with_disclaimer": sum(report["disclaimer"] for report in reports),
        "median": middle,
        "highest": {name: max(report[name] for report in reports) for name in middle},
    }


def run_stock(ticker):
    """None if the stock could not be found."""
    checked = validate_ticker(ticker)
    if not checked["ok"]:
        print(f"  {ticker:13} skipped: {checked['error']}")
        return None
    budget.PACE.wait_until_quiet()  # otherwise the waiting time for Gemini's limit would count as our time
    began = time.monotonic()
    report = build_report(ticker, checked["data"]["name"], get_llm)
    row = check_report(report, time.monotonic() - began)
    REPORTS_FOLDER.mkdir(parents=True, exist_ok=True)
    (REPORTS_FOLDER / f"{ticker}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    bad = {name: agent for name, agent in row["agents"].items()
           if agent["unmatched"] or agent["advice"] or agent["end"] not in WORKED}
    print(f"  {ticker:13} {row['requests']} requests, {row['tokens']:,} tokens, {row['seconds']} s")
    for name, agent in bad.items():
        print(f"    look at {name}: {agent['error'] or ''} unmatched {agent['unmatched']} words {agent['advice']}")
    return row


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--stocks", nargs="+", help="practice stocks instead of the kept-aside ones")
    options = parser.parse_args(argv)
    tickers = options.stocks or [stock["ticker"] for stock in load_stocks()]
    stamp = make_stamp(llm=get_llm().model, finbert=MODEL)
    try:
        score_texts(["Loaded before the first report, so that loading does not count as its time."])
    except ModelMissing as error:
        sys.exit(f"[FAILED] {error}")
    print(f"Full reports on {len(tickers)} {'practice' if options.stocks else 'kept-aside'} stocks")
    rows = [row for ticker in tickers if (row := run_stock(ticker))]
    if not rows:
        sys.exit("[FAILED] no report could be made")
    summary = summarize(rows)
    if options.stocks:
        print(json.dumps(summary, indent=2))
        return
    path = save("reports", {**stamp, "stocks": len(tickers), "summary": summary, "reports": rows})
    print(f"Saved to {path.name}, commit {stamp['commit']}")


if __name__ == "__main__":
    main()
