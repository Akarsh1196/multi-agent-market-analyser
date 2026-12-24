"""Would our two price rules have helped? A look back over 15 years. Plain maths, no AI model.

All of this was decided before the first run on real prices, so that nobody could pick the nicest result:
1. The trend rule. On the evening before each month we ask the rule of the Technical agent. If it says "up", is the
   next month better than a usual month of the same stock? This is the main question.
   Only as extra information: the answers "mixed" and "down", and the other stocks in the same month as comparison.
2. The swings. In each market and year we mark the third of the stocks with the biggest swings, calculated like the
   Risk agent does it. How many of them are in this third again in the next year? By chance it is about one third.
We say that a rule helped or misled only if "no effect" lies outside the 95% range.

Run:  make backtest-data      (once: downloads the prices and shows their big jumps)
      make backtest           (first on random prices, then on the real ones. About a minute)
"""

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date

import numpy as np
import pandas as pd

from analysis.backtest import (
    biggest_third, compare_with_itself, compare_with_others, likely_range, look_at_months, look_at_years, share_again,
)
from evaluation.random_prices import make_closes
from evaluation.stamp import FOLDER, make_stamp, save
from tools.prices import get_prices

LIST = json.loads((FOLDER / "backtest_stocks.json").read_text())
MARKETS = np.array([stock["market"] for stock in LIST["stocks"]])
PRICES = FOLDER.parent / "data" / "backtest"  # never in git, because the prices belong to Yahoo
FIRST_DAY, LAST_DAY = "2009-06-01", "2026-01-31"  # a rule needs a year before the first month and a day after the last
YEARS = [str(year) for year in range(2011, 2026)]
MONTHS = [f"{year}-{month:02}" for year in YEARS for month in range(1, 13)]
BIG_JUMP = 20  # percent in one day
HISTORIES = 200  # random ones
EFFECT = 0.5  # percentage points a month, about 6 in a year


def download(stock):
    """Save the closing prices of one stock. The returned line is about their quality and not about our rules."""
    answer = get_prices(stock["ticker"], (date.today() - date.fromisoformat(FIRST_DAY)).days)
    if not answer["ok"]:
        sys.exit(f"[FAILED] {stock['ticker']}: {answer['error']}")
    closes = pd.Series({row["date"]: row["close"] for row in answer["data"]["rows"]}).loc[:LAST_DAY]
    (PRICES / f"{stock['ticker']}.json").write_text(closes.to_json())
    changes = closes.pct_change() * 100
    jumps = ", ".join(f"{day} {change:+.0f}%" for day, change in changes.items() if abs(change) > BIG_JUMP)
    return f"{stock['ticker']:14} {closes.index[0]} to {closes.index[-1]}, {len(closes)} days, jumps: {jumps or 'none'}"


def read_pieces(stock):
    """The saved prices as a list of one series, or of two if a part of the company was split off."""
    closes, cut = pd.Series(json.loads((PRICES / f"{stock['ticker']}.json").read_text())), stock.get("cut")
    return [closes[closes.index < cut], closes[closes.index >= cut]] if cut else [closes]


def _table(looks, periods, place):
    return np.array([[look[period][place] if period in look else None for period in periods] for look in looks], object)


def collect(stocks):
    """Ask both rules about every stock. Each one is a list of price series. Returns tables with one row per stock."""
    months, years = ([{period: found for piece in pieces for period, found in function(piece).items()}
                      for pieces in stocks] for function in (look_at_months, look_at_years))
    return {
        "answers": _table(months, MONTHS, 0),
        "changes": _table(months, MONTHS, 1).astype(float),
        "swings_before": _table(years, YEARS, 0).astype(float),
        "swings_after": _table(years, YEARS, 1).astype(float),
    }


def _describe(value, pulls, nothing=0, digits=2):
    low, high = likely_range(value, pulls)
    effect = "better" if low > nothing else "worse" if high < nothing else "unclear"
    return {"value": round(float(value), digits), "low": round(low, digits), "high": round(high, digits),
            "effect": effect}


def measure_trend(answers, changes, markets):
    result = {}
    for answer in ("up", "mixed", "down", "all"):
        picked = ~np.isnan(changes) if answer == "all" else answers == answer
        result[answer] = {
            "months": int(picked.sum()),
            "average": round(float(changes[picked].mean()), 2),
            "rises": int((changes[picked] > 0).sum()),
        }
        if answer != "all":
            usual, others = compare_with_itself(changes, picked), compare_with_others(changes, picked, markets)
            result[answer] |= {"than_usual": _describe(usual.sum(), usual),
                               "than_others": _describe(others.sum(), others)}
    return result


def measure_swings(before, after, markets):
    was_high, is_high = np.zeros(before.shape, bool), np.zeros(before.shape, bool)
    by_chance = 0
    for market in np.unique(markets):
        rows = markets == market
        for year in range(before.shape[1]):
            was_high[rows, year] = biggest_third(before[rows, year])
            is_high[rows, year] = biggest_third(after[rows, year])
            by_chance += was_high[rows, year].sum() * is_high[rows, year].sum() / (~np.isnan(after[rows, year])).sum()
    share, pulls = share_again(was_high, is_high)
    chance = float(by_chance / was_high.sum())
    return {"marked": int(was_high.sum()), "again": int((was_high & is_high).sum()), "chance": round(chance, 3),
            **_describe(share, pulls, nothing=chance, digits=3)}


def measure(tables, markets):
    return {"trend": measure_trend(tables["answers"], tables["changes"], markets),
            "swings": measure_swings(tables["swings_before"], tables["swings_after"], markets)}


def try_random_prices(seed):
    """One made-up history without any pattern. Which calculation still sees one? Which notices a small real effect?"""
    tables = collect([[closes] for closes in make_closes(seed, MARKETS, FIRST_DAY, LAST_DAY)])
    alarms = measure(tables, MARKETS)
    tables["changes"] = tables["changes"] + EFFECT * (tables["answers"] == "up")
    noticed = measure(tables, MARKETS)["trend"]["up"]
    return {
        "false_alarm_usual": alarms["trend"]["up"]["than_usual"]["effect"] != "unclear",
        "false_alarm_others": alarms["trend"]["up"]["than_others"]["effect"] != "unclear",
        "false_alarm_swings": alarms["swings"]["effect"] != "unclear",
        "noticed_usual": noticed["than_usual"]["effect"] == "better",
        "noticed_others": noticed["than_others"]["effect"] == "better",
    }


def check_with_random_prices():
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 1) - 2)) as pool:
        tries = pd.DataFrame(pool.map(try_random_prices, range(HISTORIES)))
    return {"histories": HISTORIES, "effect": EFFECT, **{name: int(count) for name, count in tries.sum().items()}}


def main(options=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", action="store_true", help="only download the prices")
    if parser.parse_args(options).data:
        PRICES.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(4) as pool:
            for line in pool.map(download, LIST["stocks"]):
                print(line, flush=True)
        return
    stamp = make_stamp()
    if stamp["uncommitted_changes"]:
        sys.exit("[FAILED] commit your changes first, so that the rules are fixed before the result is known")
    if missing := [stock["ticker"] for stock in LIST["stocks"] if not (PRICES / f"{stock['ticker']}.json").exists()]:
        sys.exit(f"[FAILED] no saved prices for {len(missing)} stocks, run: make backtest-data")
    print(f"Trying the calculation on {HISTORIES} random histories ...", flush=True)
    random = check_with_random_prices()
    print(json.dumps(random), flush=True)
    result = measure(collect([read_pieces(stock) for stock in LIST["stocks"]]), MARKETS)
    save("backtest", {**stamp, "first_month": MONTHS[0], "last_month": MONTHS[-1], "stocks": len(LIST["stocks"]),
                      "without_prices": len(LIST["without_prices"]), "kept_aside": sum(LIST["kept_aside"].values()),
                      **result, "random": random})
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
