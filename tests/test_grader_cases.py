import json
from collections import Counter
from datetime import datetime, timedelta, timezone

import pytest

from evaluation import grader_cases
from evaluation.grader_cases import CaseError, apply_edits, build_pair, load_list, make_sheet, restore_data
from evaluation.stocks import load_stocks

SAVED = {
    "overview": "The mood is positive. It comes from 3 headlines.", "agreement": "No areas agree.",
    "disagreement": "No areas disagree.", "risk": "This part is missing.",
}
STOCK = {
    "ticker": "TEST", "half": "dev", "kind": "contradicts", "saved_text": "right", "mistake": "The mood is positive.",
    "edits": [["The mood is positive.", "The mood is negative."]],
}


def make_report(days_ago=10):
    """A report that was made some days ago. Its newest headline was 4 days old at that time."""
    made_on = datetime.now(timezone.utc) - timedelta(days=days_ago)
    headline = {"date": str((made_on - timedelta(days=4)).date()), "title": "Test Ltd wins an order", "summary": ""}
    scored = {**headline, "label": "positive", "confidence": 0.9, "bad_parts": []}
    sentiment = {"headlines": [scored] * 3, "skipped": 0, "average": 0.9, "overall": "positive",
                 "counts": {"positive": 3, "negative": 0, "neutral": 0}}
    data = {
        "technical": None, "fundamentals": None, "risk": None,
        "news": {"headlines": [headline]}, "sentiment": sentiment,
    }
    return {
        "ticker": "TEST", "company": "Test Ltd", "data": data, "headlines": [headline],
        "warnings": ["The mood comes from only 3 headlines."], "manager": {"output": dict(SAVED)},
        "agents": {name: {"ok": value is not None, "output": {}} for name, value in data.items()},
        "sources": {"news": {"fetched_at": made_on.isoformat(timespec="seconds")}},
    }


def test_the_list_is_balanced_and_uses_no_unseen_stock():
    stocks = load_list()["stocks"]
    tickers = {stock["ticker"] for stock in stocks}
    assert len(tickers) == len(stocks) == 12 and not tickers & {stock["ticker"] for stock in load_stocks()}
    # Each half has two of each kind, so a good result cannot come from one easy kind.
    assert set(Counter((stock["half"], stock["kind"]) for stock in stocks).values()) == {2}
    assert {stock["half"] for stock in stocks} == {"dev", "test"}
    assert {stock["kind"] for stock in stocks} == {"swapped", "contradicts", "invented"}
    assert all(stock["edits"] and all(old != new for old, new in stock["edits"]) for stock in stocks)


def test_news_keeps_the_age_it_had_on_the_day_of_the_report():
    report = make_report(days_ago=10)
    right = build_pair(STOCK, report)[0]
    assert any("The newest headline is 4 days old." in fact for fact in right["facts"])
    assert restore_data(report)["news"]["data"]["headlines"][0]["date"] != report["headlines"][0]["date"]
    assert report["headlines"][0]["date"] in right["facts"][-1]  # the grader still sees the real date


def test_a_pair_has_one_right_and_one_wrong_text_with_the_same_facts():
    right, wrong = build_pair(STOCK, make_report())
    assert (right["label"], right["kind"], right["is_saved_text"]) == ("right", None, True)
    assert (wrong["label"], wrong["kind"], wrong["is_saved_text"]) == ("wrong", "contradicts", False)
    assert right["facts"] == wrong["facts"] and right["half"] == wrong["half"]
    assert wrong["output"] == {**SAVED, "overview": "The mood is negative. It comes from 3 headlines."}
    saved, corrected = build_pair({**STOCK, "saved_text": "wrong"}, make_report())
    assert (saved["label"], saved["is_saved_text"], corrected["label"]) == ("wrong", True, "right")


def test_the_person_decides_the_label_in_the_test_half():
    for stock in load_list()["stocks"]:
        person = stock.get("person")
        assert (person is not None) == (stock["half"] == "test")
        if person:
            numbers = person["right"] + person["unsure"] + person["wrong"]
            assert sorted(numbers) == list(range(1, len(numbers) + 1))
            assert (stock["saved_text"] == "wrong") == bool(person["wrong"])


def test_unsure_sentences_go_with_both_texts_while_they_are_unchanged():
    person = {"right": [2, 3, 4, 5], "unsure": [1], "wrong": []}
    right, wrong = build_pair({**STOCK, "person": person}, make_report())
    assert right["unsure"] == ["The mood is positive."] and wrong["unsure"] == []  # the edit changed that sentence
    with pytest.raises(CaseError, match="do not fit"):
        build_pair({**STOCK, "person": {**person, "right": [2, 3, 4]}}, make_report())


def test_it_says_what_our_own_checks_notice():
    stock = {**STOCK, "edits": [["It comes from 3 headlines.", "It comes from 87 headlines."]]}
    right, wrong = build_pair(stock, make_report())
    assert right["found_by_code"] is None and "87" in wrong["found_by_code"]


@pytest.mark.parametrize("old", ["This text is not there.", "No areas"])
def test_an_edit_that_does_not_fit_exactly_once_stops(old):
    with pytest.raises(CaseError):
        apply_edits(SAVED, [[old, "something else"]])


def test_the_sheet_shows_only_saved_texts_and_no_labels():
    sheet = make_sheet(build_pair(STOCK, make_report()))
    assert "1. The mood is positive.\n2. It comes from 3 headlines." in sheet
    assert "The mood is negative." not in sheet and "contradicts" not in sheet and "our code" not in sheet


def test_a_sheet_with_answers_is_never_overwritten(tmp_path, monkeypatch):
    (tmp_path / "check_me.md").write_text("my answers")
    monkeypatch.setattr(grader_cases, "OUTPUT", tmp_path)
    with pytest.raises(SystemExit, match="already exists"):
        grader_cases.main()
    assert (tmp_path / "check_me.md").read_text() == "my answers"


def test_all_cases_are_built_from_saved_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(grader_cases, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(grader_cases, "REPORTS_FOLDER", tmp_path)
    monkeypatch.setattr(grader_cases, "load_list", lambda: {"stocks": [STOCK]})
    with pytest.raises(SystemExit, match="missing"):
        grader_cases.main()
    (tmp_path / "TEST.json").write_text(json.dumps(make_report()))
    grader_cases.main()
    cases = json.loads((tmp_path / "out" / "cases.json").read_text())
    assert [case["id"] for case in cases] == ["TEST right", "TEST wrong"]
    assert (tmp_path / "out" / "check_me.md").exists()
