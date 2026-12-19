"""Try every data tool on real data.

Run:  .venv/bin/python -m scripts.check_tools TCS.NS
"""

import sys

from tools.fundamentals import get_fundamentals
from tools.news import get_news
from tools.prices import get_prices
from tools.ticker import validate_ticker


def show(title, answer, describe):
    if answer["ok"]:
        print(f"\n[OK] {title}  (from {answer['source']}, fetched {answer['fetched_at']})")
        print(describe(answer["data"]))
    else:
        print(f"\n[FAILED] {title}: {answer['error']}")
    return answer["ok"]


def describe_prices(data):
    first, last = data["rows"][0], data["rows"][-1]
    return f"{len(data['rows'])} days, {first['date']} to {last['date']}, last close {last['close']:.2f} {data['currency']}"


def describe_fundamentals(data):
    lines = [f"{name}: {'not enough data' if value is None else value}" for name, value in data["metrics"].items()]
    lines.append(f"latest quarter: {data['latest_quarter']}, yearly reports: {len(data['years'])}")
    return "\n".join(lines)


def describe_news(data):
    lines = [f"{data['related']} of {data['found']} headlines mention the company"]
    lines += [f"- {item['date']}  {item['title']}" for item in data["headlines"]]
    return "\n".join(lines)


def main():
    profile = validate_ticker(sys.argv[1] if len(sys.argv) > 1 else "TCS.NS")
    if not show("Ticker", profile, lambda data: f"{data['ticker']} = {data['name']}"):
        return 1
    ticker, name = profile["data"]["ticker"], profile["data"]["name"]
    all_ok = [
        show("Prices", get_prices(ticker), describe_prices),
        show("Fundamentals", get_fundamentals(ticker), describe_fundamentals),
        show("News", get_news(ticker, name), describe_news),
    ]
    return 0 if all(all_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
