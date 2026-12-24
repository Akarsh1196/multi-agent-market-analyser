import json
import subprocess

import numpy as np
import pandas as pd
import pytest

from evaluation import backtest, page
from evaluation.random_prices import make_closes
from tools.ticker import TICKER_PATTERN


def test_the_list_holds_all_60_members():
    stocks = backtest.LIST["stocks"]
    tickers = [stock["ticker"] for stock in stocks]
    assert len(set(tickers)) == len(tickers) and all(TICKER_PATTERN.fullmatch(ticker) for ticker in tickers)
    for market, count in backtest.LIST["kept_aside"].items():
        named = [stock for stock in stocks + backtest.LIST["without_prices"] if stock["market"] == market]
        assert len(named) + count == 30
    assert all(stock["ticker"].endswith(".NS") == (stock["market"] == "Sensex") for stock in stocks)


@pytest.mark.parametrize("day, month", [("2011-06-15", "2011-06"), ("2011-06-01", "2011-05")])
def test_a_split_off_part_does_not_look_like_a_crash(monkeypatch, tmp_path, day, month):
    """On the first day of June, the crash would be the end of May."""
    days = pd.bdate_range("2010-01-01", "2013-12-31").strftime("%Y-%m-%d")
    closes = pd.Series([100 * 1.001 ** number for number in range(len(days))], index=days)
    closes[closes.index >= day] *= 0.6
    (tmp_path / "A.json").write_text(closes.to_json())
    monkeypatch.setattr(backtest, "PRICES", tmp_path)
    crash, cut = (backtest.collect([backtest.read_pieces({"ticker": "A", **more})]) for more in ({}, {"cut": day}))
    months = np.array(backtest.MONTHS)
    assert "down" in crash["answers"] and crash["changes"][0][months == month] < -30
    assert set(cut["answers"][0]) == {"up", None} and np.nanmin(cut["changes"]) > 0
    without = months[np.isnan(cut["changes"][0]) & (months < "2013")]
    assert without[0] == month and without[-1] == "2012-03"  # 200 new days are needed after the cut
    assert np.isnan(cut["swings_after"][0][:2]).all() and not np.isnan(crash["swings_after"][0][:2]).any()


def test_random_prices_and_a_real_effect(monkeypatch):
    """No pattern in this history, so nothing should be found. A big effect must be found.

    By design, about one history in twenty raises a false alarm. Number 4 is not one of them.
    """
    markets = np.array(["a"] * 6 + ["b"] * 6)
    monkeypatch.setattr(backtest, "MARKETS", markets)
    monkeypatch.setattr(backtest, "EFFECT", 5)
    seen = backtest.try_random_prices(4)
    assert seen == {"false_alarm_usual": False, "false_alarm_others": False, "false_alarm_swings": False,
                    "noticed_usual": True, "noticed_others": True}


def test_random_prices_swing_as_much_as_they_say():
    closes = make_closes(1, ["a"] * 30, "2010-01-01", "2025-12-31")
    changes = pd.DataFrame(closes).T.pct_change().dropna()
    assert (changes.std() * 252 ** 0.5).mean() == pytest.approx((0.17 ** 2 + 0.25 ** 2) ** 0.5, abs=0.02)
    assert changes.corr().values[0, 1:].mean() == pytest.approx(0.17 ** 2 / (0.17 ** 2 + 0.25 ** 2), abs=0.05)


def test_the_result_counts_every_month_once():
    markets = np.array(["a"] * 3 + ["b"] * 3)
    closes = make_closes(5, markets, backtest.FIRST_DAY, backtest.LAST_DAY)
    # The second stock has much bigger swings than the others, in every year.
    closes[1] = 100 * (closes[1].pct_change().fillna(0) * 3 + 1).cumprod()
    result = backtest.measure(backtest.collect([[series] for series in closes]), markets)
    trend, swings = result["trend"], result["swings"]
    assert trend["all"]["months"] == 6 * 180 == sum(trend[answer]["months"] for answer in ("up", "mixed", "down"))
    assert trend["all"]["rises"] == sum(trend[answer]["rises"] for answer in ("up", "mixed", "down"))
    assert swings["marked"] == 2 * 15 and swings["again"] >= 15 and swings["chance"] == pytest.approx(1 / 3, abs=0.001)
    assert json.loads(json.dumps(result)) == result  # only plain numbers, so it can be saved


@pytest.mark.parametrize("value, effect", [(3, "better"), (-3, "worse"), (1, "unclear")])
def test_only_a_range_without_zero_is_an_effect(value, effect):
    assert backtest._describe(value, np.array([1.0]))["effect"] == effect


def make_result(trend, swings):
    numbers = {"value": -0.0, "low": -0.25, "high": 0.25}
    months = {"months": 200, "average": 1.2, "rises": 110}
    answers = {"up": trend, "mixed": "unclear", "down": "better"}
    return {
        "date": "2026-01-02", "commit": "another", "uncommitted_changes": False, "stocks": 53, "without_prices": 4,
        "kept_aside": 3, "first_month": "2011-01", "last_month": "2025-12",
        "trend": {name: months | {"than_usual": numbers | {"effect": effect}, "than_others": numbers}
                  for name, effect in answers.items()} | {"all": months},
        "swings": {"marked": 270, "again": 135, "chance": 0.341, "low": 0.44, "high": 0.56, "effect": swings},
        "random": {"histories": 200, "effect": 0.5, "false_alarm_usual": 9, "false_alarm_others": 11,
                   "false_alarm_swings": 8, "noticed_usual": 60, "noticed_others": 150},
    }


@pytest.mark.parametrize("trend, first, swings, second", [
    ("better", "Yes, a bit", "worse", "No, even less often"),
    ("worse", "No, it was worse", "better", "Yes, more often"),
    ("unclear", "We cannot tell. The likely range includes 0", "unclear", "We cannot tell. The likely range includes chance"),
])
def test_the_page_gives_the_answer_that_fits_the_numbers(trend, first, swings, second):
    text = page.make_page({name: page.load(name) for name in page.SECTIONS} | {"backtest": make_result(trend, swings)})
    assert "2026-01-02, commit `another`, no AI model" in text and "different versions" not in text
    assert f"better than a usual month of the same stock?** {first}" in text  # "down" was better, but nobody asked that
    assert f"again in the next year?** {second}" in text
    assert "| up | 110 of 200 (55%) | +1.20% | +0.00 (-0.25 to +0.25) | +0.00 (-0.25 to +0.25) |" in text
    assert "135 of 270 (50%), likely 44% to 56% |" in text and "| By chance | 34% |" in text
    assert "53 of the 60 companies" in text and "About 10 are normal" in text


def test_the_saved_result_belongs_to_the_rules_of_today():
    """If this fails, a price rule or the test itself was changed after the run. Then run: make backtest"""
    files = ["analysis/technical.py", "analysis/risk.py", "analysis/backtest.py", "evaluation/backtest.py",
             "evaluation/backtest_stocks.json", "evaluation/random_prices.py"]
    result = page.load("backtest")
    assert not result["uncommitted_changes"]
    root = backtest.FOLDER.parent
    assert all((root / name).is_file() for name in files)  # git says nothing about a wrong path
    changes = subprocess.run(["git", "diff", "--stat", result["commit"], "--", *files], cwd=root,
                             capture_output=True, text=True, check=True)
    assert changes.stdout == ""


def test_nothing_runs_before_the_rules_are_committed(monkeypatch):
    monkeypatch.setattr(backtest, "make_stamp", lambda: {"uncommitted_changes": True})
    monkeypatch.setattr(backtest, "check_with_random_prices", lambda: pytest.fail("it started"))
    with pytest.raises(SystemExit, match="commit your changes first"):
        backtest.main([])
