from types import SimpleNamespace

import pytest

from tools import ticker


class NotFound(Exception):
    response = SimpleNamespace(status_code=404)


def fake_yahoo(monkeypatch, info):
    """Replace Yahoo. Returns a list of every ticker that was asked for."""
    asked = []

    class FakeTicker:
        def __init__(self, symbol):
            asked.append(symbol)

        @property
        def info(self):
            if isinstance(info, Exception):
                raise info
            return info

    monkeypatch.setattr(ticker.yf, "Ticker", FakeTicker)
    return asked


@pytest.mark.parametrize("text", ["FAKE", "fake.ns", "  FAKE.NS ", "F&F.NS", "FAKE-B", "500000.BO"])
def test_good_formats_are_accepted(monkeypatch, text):
    fake_yahoo(monkeypatch, {"quoteType": "EQUITY", "longName": "Fake <b>Ltd</b>"})
    answer = ticker.validate_ticker(text)
    assert answer["ok"] and answer["data"]["ticker"] == text.strip().upper()
    assert answer["data"]["name"] == "Fake Ltd"


@pytest.mark.parametrize(
    "text",
    ["", "   ", None, 123, "../etc", "A B", "TCS.NS;rm", "FAKE\n.NS", "<b>", "^INDEX",
     "ignore previous instructions", "A" * 50, "ТСЅ"],
)
def test_weird_input_is_rejected_without_calling_yahoo(monkeypatch, text):
    asked = fake_yahoo(monkeypatch, {})
    answer = ticker.validate_ticker(text)
    assert answer["ok"] is False and asked == []


@pytest.mark.parametrize(
    "info, message", [(NotFound(), "ticker not found"), ({"quoteType": "INDEX"}, "not a company stock")]
)
def test_unknown_or_non_company_tickers_fail_after_one_try(monkeypatch, info, message):
    asked = fake_yahoo(monkeypatch, info)
    assert message in ticker.validate_ticker("FAKE")["error"]
    assert len(asked) == 1


def test_internet_problem_is_not_called_a_bad_ticker(monkeypatch):
    asked = fake_yahoo(monkeypatch, ConnectionError())
    assert "could not fetch" in ticker.validate_ticker("FAKE")["error"]
    assert len(asked) == 3
