import pandas as pd
import pytest

from tools import prices


def fake_yahoo(monkeypatch, table):
    class FakeTicker:
        history_metadata = {"currency": "INR"}

        def __init__(self, ticker):
            pass

        def history(self, **kwargs):
            return table

    monkeypatch.setattr(prices.yf, "Ticker", FakeTicker)


def make_table(closes):
    days = pd.date_range("2026-01-01", periods=len(closes), tz="Asia/Kolkata")
    return pd.DataFrame({"Open": 1.0, "High": 2.0, "Low": 0.5, "Close": closes, "Volume": 100}, index=days)


def test_prices_become_simple_rows_and_broken_days_are_skipped(monkeypatch):
    fake_yahoo(monkeypatch, make_table([1.5, float("nan"), 1.8]))
    answer = prices.get_prices("FAKE.NS")
    assert answer["ok"] and answer["data"]["currency"] == "INR"
    assert [row["date"] for row in answer["data"]["rows"]] == ["2026-01-01", "2026-01-03"]
    assert answer["data"]["rows"][0] == {
        "date": "2026-01-01", "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 100.0,
    }


@pytest.mark.parametrize("closes", [[], [float("nan")]])
def test_no_usable_prices_is_a_clear_error(monkeypatch, closes):
    fake_yahoo(monkeypatch, make_table(closes))
    answer = prices.get_prices("FAKE.NS")
    assert answer["ok"] is False and "not enough data" in answer["error"]
