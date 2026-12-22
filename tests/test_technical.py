import pandas as pd
import pytest

from analysis.technical import average, average_line, calculate_technical, get_technical, percent_from, rsi, rsi_zone, trend


def make_rows(closes):
    return [{"date": f"day {i}", "open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1} for i, c in enumerate(closes)]


def test_average_uses_only_the_last_days():
    assert average(pd.Series([100, 1, 2, 3]), 3) == 2
    assert average(pd.Series([1, 2]), 3) is None


def test_average_line_starts_when_there_are_enough_days():
    rows = make_rows([1, 2, 6, 7])
    assert average_line(rows, 3) == [{"date": "day 2", "value": 3}, {"date": "day 3", "value": 5}]
    assert average_line(rows, 5) == []


def test_the_chart_and_the_report_show_the_same_average():
    rows = make_rows([100 + (day * 37) % 23 + day / 7 for day in range(260)])
    facts = calculate_technical(rows)
    assert round(average_line(rows, 50)[-1]["value"], 2) == facts["average_50"]
    assert round(average_line(rows, 200)[-1]["value"], 2) == facts["average_200"]


def test_rsi_matches_a_hand_calculation():
    # Changes: +2, -1, +3. With days=2 the first averages are gain 1 and loss 0.5.
    # Next day: gain (1*1 + 3)/2 = 2 and loss (0.5*1 + 0)/2 = 0.25. RSI = 100 * 2 / 2.25 = 88.89
    assert rsi(pd.Series([10, 12, 11, 14]), days=2) == pytest.approx(88.888, abs=0.001)


@pytest.mark.parametrize("closes, expected", [([1, 2, 3, 4], 100), ([4, 3, 2, 1], 0), ([5, 5, 5, 5], None), ([1, 2], None)])
def test_rsi_special_cases(closes, expected):
    assert rsi(pd.Series(closes), days=2) == expected


@pytest.mark.parametrize("value, zone", [(70, "overbought"), (69.9, "neutral"), (30, "oversold"), (None, None)])
def test_rsi_zone(value, zone):
    assert rsi_zone(value) == zone


@pytest.mark.parametrize(
    "close, short, long, expected",
    [(3, 2, 1, "up"), (1, 2, 3, "down"), (3, 1, 2, "mixed"), (3, 2, None, None)],
)
def test_trend(close, short, long, expected):
    assert trend(close, short, long) == expected


def test_percent_from():
    assert percent_from(90, 100) == pytest.approx(-10)
    assert percent_from(90, None) is None


def test_steady_rise_gives_an_up_trend_with_correct_levels():
    facts = calculate_technical(make_rows(range(1, 301)))
    assert facts["trend"] == "up" and facts["rsi"] == 100 and facts["last_date"] == "day 299"
    assert facts["average_50"] == 275.5 and facts["average_200"] == 200.5
    assert (facts["support"], facts["resistance"]) == (240, 301)  # last 60 days: closes 241 to 300


def test_young_stock_has_gaps_instead_of_guesses():
    facts = calculate_technical(make_rows(range(1, 31)))
    assert facts["rsi"] == 100
    assert facts["trend"] is facts["average_50"] is facts["support"] is None


def test_errors_and_short_histories_are_passed_on():
    failed = {"ok": False, "error": "no internet", "data": None, "source": "Fake", "fetched_at": "now"}
    assert get_technical(failed) is failed
    short = {**failed, "ok": True, "data": {"currency": "INR", "rows": make_rows([1, 2, 3])}}
    assert "not enough data" in get_technical(short)["error"]
