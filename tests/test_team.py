import pytest

from agents import team
from agents.budget import Budget
from agents.runner import make_failure
from tests.test_news_agent import make_news


def make_result(name):
    return {"agent": name, "ok": True, "output": {}, "error": None, "model": "fake", "llm_calls": 1}


@pytest.fixture
def runners(monkeypatch):
    """Simple agents that always work. A test can replace one."""
    working = {name: lambda company, data, llm, name=name: make_result(name) for name in team.RUNNERS}
    monkeypatch.setattr(team, "RUNNERS", working)
    return working


DATA = dict.fromkeys(["technical", "fundamentals", "risk", "news", "sentiment"])


def test_all_agents_run_and_keep_their_order(runners):
    seen = []
    results = team.run_team("Fake Motors", DATA, Budget(lambda **hooks: None), lambda result: seen.append(result["agent"]))
    assert list(results) == list(DATA) and sorted(seen) == sorted(DATA)


def test_one_crash_does_not_stop_the_others(runners):
    def crash(company, data, llm):
        raise ValueError("secret detail")

    runners["risk"] = crash
    results = team.run_team("Fake Motors", DATA, Budget(lambda **hooks: None))
    assert results["risk"]["error"] == "agent failed (ValueError)"  # no internal details
    assert [name for name, result in results.items() if result["ok"]] == ["technical", "fundamentals", "news", "sentiment"]


def test_warnings_name_failures_old_news_and_the_single_source(monkeypatch):
    monkeypatch.setattr(team, "newest_age_days", lambda headlines: 40)
    news = make_news("One", "Two")
    data = {**dict.fromkeys(DATA, {"ok": True}), "news": news, "sentiment": news}
    results = {name: make_result(name) for name in DATA} | {"risk": make_failure("risk", "no prices")}
    text = "\n".join(team.find_warnings(data, results))
    assert "The Risk agent could not run: no prices" in text
    assert "newest headline is 40 days old" in text and "only 2 headlines, and the newest" in text
    assert "not checked against a second one" in text


def test_recent_news_gives_no_age_warning(monkeypatch):
    monkeypatch.setattr(team, "newest_age_days", lambda headlines: 2)
    failed = {"ok": False}
    data = {"news": make_news("One"), "sentiment": failed, "fundamentals": failed}
    assert team.find_warnings(data, {}) == []


def test_ten_headlines_are_not_called_only(monkeypatch):
    monkeypatch.setattr(team, "newest_age_days", lambda headlines: 2)
    news = make_news(*["One"] * 10)
    warning = team.find_warnings({"news": news, "sentiment": news, "fundamentals": {"ok": False}}, {})[0]
    assert "comes from 10 headlines." in warning
