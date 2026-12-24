import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from analysis.history import describe_change, find_changed, make_view
from analysis.signals import find_signals
from api import memory as memory_file
from api.memory import Memory

YEARS = {"latest": 5, "one_year": 4.0, "pace": None}


def make_report(trend="up", mood="positive", growth=3.0, ticker="FAKE.NS", **changes):
    data = {
        "technical": {"trend": trend, "close": 105.5, "last_date": "2026-12-18", "currency": "INR", "rsi": 49.7},
        "fundamentals": {"revenue": YEARS, "net_income": YEARS, "quarter_revenue_growth": growth,
                         "quarter_eps_growth": growth, "made_loss": False, "pe_trailing": 17.5},
        "risk": {"volatility": 31.5},
        "news": {"headlines": [{"title": "SECRET HEADLINE", "date": "2026-12-18"}]},
        "sentiment": {"overall": mood, "average": 0.4, "headlines": [{"title": "SECRET HEADLINE", "date": "2026-12-18"}]},
    }
    return {"ticker": ticker, "company": "Fake", "data": data | changes,
            "manager": {"ok": True, "output": {"overview": "SECRET TEXT"}}}


@pytest.fixture
def days():
    return ["2026-12-01"]


@pytest.fixture
def memory(tmp_path, days):
    return Memory(tmp_path / "new folder" / "memory.sqlite3", lambda: days[-1])


def save_on(memory, days, day, **report):
    days.append(day)
    memory.save(make_report(**report))


def test_it_remembers_directions_and_figures_but_no_texts(memory, tmp_path):
    memory.save(make_report())
    assert memory.load("FAKE.NS") == {"changes": [], "views": [{
        "ticker": "FAKE.NS", "day": "2026-12-01", "trend": "positive", "growth": "positive", "mood": "positive",
        "mood_is_weak": 1, "price": 105.5, "price_date": "2026-12-18", "currency": "INR", "rsi": 49.7,
        "volatility": 31.5, "pe": 17.5, "mood_score": 0.4, "changed": [],
    }]}
    assert b"SECRET" not in (tmp_path / "new folder" / "memory.sqlite3").read_bytes()


def test_the_directions_are_the_ones_of_the_report():
    data = make_report(trend="down", mood="mixed", growth=-2.0)["data"]
    view = make_view({"data": data})
    shown = [signal["direction"] for signal in find_signals({name: {"ok": True, "data": item} for name, item in data.items()})]
    assert [view["trend"], view["growth"], view["mood"]] == shown == ["negative", "mixed", "mixed"]


def test_it_shows_what_changed_with_the_newest_first(memory, days):
    save_on(memory, days, "2026-12-01", mood="neutral")
    save_on(memory, days, "2026-12-20", trend="down")
    save_on(memory, days, "2026-12-10", mood="neutral")  # saved last, but it is not the newest day
    answer = memory.load("FAKE.NS")
    assert [view["day"] for view in answer["views"]] == ["2026-12-20", "2026-12-10", "2026-12-01"]
    assert [view["changed"] for view in answer["views"]] == [["price trend", "headline mood"], [], []]
    assert answer["changes"] == ["Price trend went from positive to negative", "Headline mood went from neutral to positive",
                                 "The same as before: business growth"]


def test_a_second_report_on_the_same_day_replaces_the_first(memory):
    memory.save(make_report())
    memory.save(make_report(trend="down"))
    assert [view["trend"] for view in memory.load("FAKE.NS")["views"]] == ["negative"]


def test_missing_data_is_not_a_change(memory, days):
    save_on(memory, days, "2026-12-01")
    save_on(memory, days, "2026-12-02", technical=None, risk=None)
    answer = memory.load("FAKE.NS")
    assert answer["views"][0]["changed"] == [] and answer["views"][0]["price"] is answer["views"][0]["trend"] is None
    assert answer["changes"] == ["The same as before: business growth, headline mood", "Not enough data to compare: price trend"]


def test_a_report_without_any_data_is_not_remembered(memory):
    memory.save(make_report(technical=None, fundamentals=None, risk=None, news=None, sentiment=None))
    assert memory.load("FAKE.NS") == {"views": [], "changes": []}


def test_each_stock_has_its_own_history(memory):
    memory.save(make_report())
    memory.save(make_report(ticker="OTHER"))
    assert len(memory.load("OTHER")["views"]) == 1
    assert memory.load("' OR 1=1 --")["views"] == []


def test_a_long_history_is_cut_but_its_last_row_is_still_compared(memory, days, monkeypatch):
    monkeypatch.setattr(memory_file, "SHOWN", 2)
    for day, trend in (("2026-12-01", "up"), ("2026-12-02", "down"), ("2026-12-03", "down")):
        save_on(memory, days, day, trend=trend)
    views = memory.load("FAKE.NS")["views"]
    assert [(view["day"], view["changed"]) for view in views] == [("2026-12-03", []), ("2026-12-02", ["price trend"])]


def test_reading_creates_no_file_and_a_restart_forgets_nothing(tmp_path):
    path = tmp_path / "memory.sqlite3"
    assert Memory(path).load("FAKE.NS")["views"] == [] and not path.exists()
    Memory(path).save(make_report())
    assert len(Memory(path).load("FAKE.NS")["views"]) == 1


def test_many_reports_can_finish_at_the_same_moment(memory):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda number: memory.save(make_report(ticker=f"F{number}")), range(30)))
    assert all(memory.load(f"F{number}")["views"] for number in range(30))


def test_a_damaged_file_is_an_error_that_the_api_can_catch(tmp_path):
    (tmp_path / "memory.sqlite3").write_text("this is not a database " * 50)
    for call in (lambda memory: memory.load("FAKE.NS"), lambda memory: memory.save(make_report())):
        with pytest.raises(sqlite3.Error):
            call(Memory(tmp_path / "memory.sqlite3"))


def test_the_words_for_a_change():
    old = {"trend": "mixed", "growth": None, "mood": "neutral"}
    assert find_changed(old, old) == []
    assert describe_change({**old, "trend": "negative"}, old) == [
        "Price trend went from mixed to negative", "The same as before: headline mood",
        "Not enough data to compare: business growth"]
