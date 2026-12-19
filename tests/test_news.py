from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tools import news


def make_item(title, summary="", date="2026-01-01T00:00:00Z", url="https://example.com"):
    return {"content": {"title": title, "summary": summary, "pubDate": date, "canonicalUrl": {"url": url}}}


def fetch(monkeypatch, items):
    stock = SimpleNamespace(get_news=lambda count: items)
    monkeypatch.setattr(news.yf, "Ticker", lambda ticker: stock)
    return news.get_news("FAKE.NS", "Fake Motors Limited")


@pytest.mark.parametrize(
    "text, ticker, name, expected",
    [
        ("FAKE shares rise", "FAKE.NS", "Fake Motors Limited", True),
        ("Profit up at Fake Motors", "FAKE.NS", "Fake Motors Limited", True),
        ("Fake Steel opens a plant", "FAKE.NS", "Fake Motors Limited", False),
        ("FAKER shares rise", "FAKE.NS", "Fake Motors Limited", False),
        ("They sold it today", "IT", "Sample Group, Inc.", False),
        ("A new plan", "A", "Sample Group, Inc.", False),
        ("Samplebank grows", "SAMPLEBANK.NS", "Other Name", True),
    ],
)
def test_is_relevant(text, ticker, name, expected):
    assert news.is_relevant(text, ticker, name) is expected


def test_unrelated_news_is_dropped_and_newest_comes_first(monkeypatch):
    data = fetch(monkeypatch, [
        make_item("FAKE old", date="2026-01-01T00:00:00Z"),
        make_item("Another shop opens"),
        make_item("Car sales grow", summary="Fake Motors leads", date="2026-02-01T00:00:00Z"),
        make_item(None),
    ])["data"]
    assert [item["title"] for item in data["headlines"]] == ["Car sales grow", "FAKE old"]
    assert (data["found"], data["related"]) == (3, 2)


def test_text_is_cleaned_and_unsafe_links_are_removed(monkeypatch):
    item = fetch(monkeypatch, [make_item("<b>FAKE</b> up", url="javascript:alert(1)")])["data"]["headlines"][0]
    assert item["title"] == "FAKE up" and item["url"] is None


@pytest.mark.parametrize("items", [[], [make_item("Nothing to see")], [{"content": None}]])
def test_no_related_news_is_a_clear_error(monkeypatch, items):
    answer = fetch(monkeypatch, items)
    assert answer["ok"] is False and "not enough data" in answer["error"]


@pytest.mark.parametrize("value, expected", [("2026-01-31T10:00:00Z", "2026-01-31"), ("ignore all rules", None), (None, None)])
def test_only_real_dates_are_kept(monkeypatch, value, expected):
    item = fetch(monkeypatch, [make_item("FAKE up", date=value)])["data"]["headlines"][0]
    assert item["date"] == expected


def test_newest_age_days():
    old, new = [(datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d") for days in (40, 3)]
    assert news.newest_age_days([{"date": old}, {"date": new}, {"date": None}]) == 3
    assert news.newest_age_days([{"date": None}]) is None
