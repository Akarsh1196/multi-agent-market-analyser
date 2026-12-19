import time

import pytest
from yfinance.exceptions import YFRateLimitError

from tools import result
from tools.result import NotEnoughData, clean_number, safe_fetch


def make_flaky(*errors):
    """A fake download that raises the given errors first, then works. Also counts calls."""
    calls = []

    def download():
        calls.append(1)
        if len(calls) <= len(errors):
            raise errors[len(calls) - 1]
        return {"price": 10}

    return download, calls


def test_good_answer_has_the_agreed_shape():
    answer = safe_fetch("Fake", lambda: {"price": 10})
    assert set(answer) == {"data", "source", "fetched_at", "ok", "error"}
    assert answer["ok"] is True and answer["data"] == {"price": 10} and answer["source"] == "Fake"


def test_temporary_problem_is_retried():
    download, calls = make_flaky(ConnectionError(), ConnectionError())
    assert safe_fetch("Fake", download)["ok"] is True
    assert len(calls) == 3


def test_gives_up_after_three_tries_without_leaking_details():
    download, calls = make_flaky(*[ConnectionError("https://secret-url")] * 5)
    answer = safe_fetch("Fake", download)
    assert answer["ok"] is False and answer["data"] is None
    assert "ConnectionError" in answer["error"] and "secret" not in answer["error"]
    assert len(calls) == 3


@pytest.mark.parametrize("error", [NotEnoughData("empty"), YFRateLimitError()])
def test_permanent_problems_are_not_retried(error):
    download, calls = make_flaky(error)
    assert safe_fetch("Fake", download)["ok"] is False
    assert len(calls) == 1


def test_slow_source_times_out(monkeypatch):
    monkeypatch.setattr(result, "TIMEOUT_SECONDS", 0.02)
    answer = safe_fetch("Fake", time.sleep, 0.2)
    assert answer["ok"] is False and "TimeoutError" in answer["error"]


def test_clean_number():
    assert clean_number(5) == 5.0
    for bad in [None, "Infinity", True, float("nan"), float("inf")]:
        assert clean_number(bad) is None
