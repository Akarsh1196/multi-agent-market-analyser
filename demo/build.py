"""Makes everything that the public demo shows. The data is made up, but the real agents write the reports.

Run:  make demo-data    about 30 LLM requests, needs a key in .env and FinBERT
      make demo-data ARGS=--resume       only the reports and debates that are still missing
      make demo-data ARGS=--data-only    only prices, headlines and company numbers, no LLM

A report or a debate is written again only if one of its agents failed, and never because we did not like its text.
"""

import argparse
import json
import sys
from datetime import date

from agents.debate import run_debate
from agents.llm import get_llm
from agents.manager_agent import build_report
from agents.team import analyse
from analysis.history import describe_change, find_changed, make_view
from analysis.signals import ENOUGH_HEADLINES
from demo import source
from demo.companies import (COMPANIES, CURRENCY, EXCHANGE, LAST_DAY, MARKET_NAME, SOURCE, make_all_prices, make_fundamentals,
                            make_news)
from evaluation.reports import check_report
from tools.news import OLD_NEWS_DAYS
from tools.result import make_ok

TRIES = 6  # on 2026-12-26 Google was overloaded, and our checks refused some arguments too
# Days for "How the view changed". The made-up quarter ended before them, so the company numbers
# were the same, and every company already had a headline.
PAST_DAYS = ("2026-11-13", "2026-11-27", "2026-12-11", LAST_DAY)


def write(name, content):
    path = source.FOLDER / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def as_prices(rows):
    return {"currency": CURRENCY, "adjusted": True, "rows": rows}


def write_data():
    prices, market = make_all_prices()
    made_at = make_ok(None, SOURCE)["fetched_at"]
    write(source.MARKET, {"made_at": made_at, "prices": as_prices(market)})
    for ticker, company in COMPANIES.items():
        write(f"{source.COMPANIES}/{ticker}", {
            "made_at": made_at,
            "profile": {"ticker": ticker, "name": company["name"], "exchange": EXCHANGE, "currency": CURRENCY},
            "prices": as_prices(prices[ticker]),
            "fundamentals": make_fundamentals(company, prices[ticker][-1]["close"]),
            "news": make_news(company),
        })


def collect(ticker, company):
    return analyse(ticker, company, source.get_prices(ticker), source.get_market(), MARKET_NAME,
                   source.get_fundamentals(ticker), source.get_news(ticker))


def view_on(ticker, day):
    """What our rules would have said on an earlier day, from the made-up data up to that day."""
    company = COMPANIES[ticker]
    prices, market = ([row for row in answer["data"]["rows"] if row["date"] <= day]
                      for answer in (source.get_prices(ticker), source.get_market()))
    news = make_news(company, day)
    data = analyse(ticker, company["name"], make_ok(as_prices(prices), SOURCE), make_ok(as_prices(market), SOURCE), MARKET_NAME,
                   make_ok(make_fundamentals(company, prices[-1]["close"]), SOURCE), make_ok(news, SOURCE))
    view = make_view({"data": {name: item["data"] for name, item in data.items()}})
    # The rule asks how old the news is today. Here it must be the age on that day.
    age = (date.fromisoformat(day) - date.fromisoformat(news["headlines"][0]["date"])).days
    labelled = data["sentiment"]["data"]["headlines"]
    return {**view, "mood_is_weak": len(labelled) < ENOUGH_HEADLINES or age > OLD_NEWS_DAYS, "day": day, "changed": []}


def write_history():
    history = {}
    for ticker in COMPANIES:
        views = [view_on(ticker, day) for day in reversed(PAST_DAYS)]
        for new, old in zip(views, views[1:]):
            new["changed"] = find_changed(new, old)
        history[ticker] = {"views": views, "changes": describe_change(*views[:2])}
    write(source.HISTORY, history)


def repeat(what, make, find_answers):
    """The first try in which every agent worked."""
    for attempt in range(1, TRIES + 1):
        result = make()
        failed = [answer["error"] for answer in find_answers(result) if not answer["ok"]]
        print(f"  {what}, try {attempt}: {'all agents worked' if not failed else failed}", flush=True)
        if not failed:
            return result
    sys.exit(f"[FAILED] {what}: an agent failed {TRIES} times")


def write_report(ticker, company):
    report = repeat(f"{ticker} report", lambda: build_report(ticker, company["name"], get_llm, collect=collect),
                    lambda result: [*result["agents"].values(), result["manager"]])
    write(f"reports/{ticker}", report)
    for name, agent in check_report(report, 0)["agents"].items():
        if agent["unmatched"] or agent["advice"]:
            print(f"    look at {name}: figures {agent['unmatched']}, words {agent['advice']}")


def write_debate(ticker):
    report = json.loads((source.REPORTS / f"{ticker}.json").read_text(encoding="utf-8"))
    write(f"debates/{ticker}", repeat(f"{ticker} debate", lambda: run_debate(report, get_llm),
                                      lambda result: [result["bull"], result["bear"], result["manager"]]))


def write_texts(only_missing):
    for ticker, company in COMPANIES.items():
        if not (only_missing and (source.REPORTS / f"{ticker}.json").exists()):
            write_report(ticker, company)
        if not (only_missing and (source.FOLDER / "debates" / f"{ticker}.json").exists()):
            write_debate(ticker)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-only", action="store_true", help="no LLM. The saved reports then may not fit the data any more")
    parser.add_argument("--resume", action="store_true", help="keep the data and all finished texts, and write the missing ones")
    options = parser.parse_args(argv)
    if not options.resume:
        write_data()
        write_history()
    if not options.data_only:
        write_texts(only_missing=options.resume)
    print(f"Saved in {source.FOLDER}")


if __name__ == "__main__":
    main()
