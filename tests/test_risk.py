import pandas as pd
import pytest

from analysis.risk import beta_and_correlation, change_between, find_market, get_risk, max_drawdown, volatility


def make_closes(changes, start=100.0):
    """Turn daily changes such as 0.01 (+1%) into closing prices with dates."""
    closes = [start]
    for change in changes:
        closes.append(closes[-1] * (1 + change))
    days = pd.date_range("2026-01-01", periods=len(closes)).strftime("%Y-%m-%d")
    return pd.Series(closes, index=days)


def make_prices(closes):
    rows = [{"date": day, "close": close} for day, close in closes.items()]
    return {"ok": True, "error": None, "source": "Fake", "fetched_at": "now", "data": {"currency": "INR", "rows": rows}}


WAVE = [0.01, -0.01, 0.02, -0.015] * 25  # 100 days


def test_volatility_matches_a_hand_calculation():
    # Returns +10% and -10%: average 0, sample deviation 14.142%. For a year: 14.142 * sqrt(252) = 224.5
    assert volatility(pd.Series([0.10, -0.10])) == pytest.approx(224.5, abs=0.01)


def test_max_drawdown_finds_the_biggest_fall_not_the_last_one():
    closes = pd.Series([100, 120, 90, 130, 117], index=["a", "b", "c", "d", "e"])
    assert max_drawdown(closes) == (pytest.approx(-25), "b", "c")  # 120 to 90, not 130 to 117


def test_price_that_only_rises_has_no_drawdown():
    assert max_drawdown(pd.Series([1, 2, 3], index=["a", "b", "c"]))[0] == 0


def test_market_change_uses_the_same_dates_as_the_stock():
    market = pd.Series([200, 210, 189, 100], index=["a", "b", "c", "e"])
    assert change_between(market, "b", "c") == pytest.approx(-10)  # 210 to 189, the later fall to 100 is ignored
    assert change_between(market, "b", "d") == pytest.approx(-10)  # "d" is a holiday, so the close of "c" is used
    assert change_between(market.loc["b":], "a", "c") is None  # no market price on the first date


def test_stock_that_moves_twice_as_much_has_beta_two():
    beta, correlation = beta_and_correlation(make_closes([2 * change for change in WAVE]), make_closes(WAVE))
    assert beta == pytest.approx(2) and correlation == pytest.approx(1)


def test_beta_uses_only_shared_days():
    market = make_closes(WAVE)
    holiday_gap = market.drop(market.index[10])
    assert beta_and_correlation(market, holiday_gap)[0] == pytest.approx(1)


@pytest.mark.parametrize(
    "ticker, name", [("FAKE.NS", "Nifty 50"), ("500000.BO", "Sensex"), ("FAKE", "S&P 500"), ("FAKE.L", None)]
)
def test_find_market(ticker, name):
    market = find_market(ticker)
    assert (market and market[1]) == name


def test_full_result():
    prices = make_prices(make_closes(WAVE))
    data = get_risk(prices, prices, "Fake Index")["data"]
    assert data["beta_percent_from_market"] == 0
    assert data["beta"] == 1 and data["correlation"] == 1 and data["volatility"] == data["market_volatility"]
    assert data["max_drawdown"] == data["market_change_same_dates"]
    assert data["max_drawdown"] < 0 and data["percent_from_peak"] <= 0


@pytest.mark.parametrize("market", [None, {"ok": False, "error": "no internet"}])
def test_without_market_data_only_beta_is_missing(market):
    data = get_risk(make_prices(make_closes(WAVE)), market, None)["data"]
    assert data["beta"] is data["correlation"] is data["market_volatility"] is data["market_change_same_dates"] is None
    assert data["volatility"] > 0


def test_errors_and_short_histories_are_passed_on():
    failed = {"ok": False, "error": "no internet"}
    assert get_risk(failed, None, None) is failed
    assert "not enough data" in get_risk(make_prices(make_closes([0.01] * 10)), None, None)["error"]
