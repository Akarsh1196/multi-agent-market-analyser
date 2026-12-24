import pytest

from agents.budget import Pace
from evaluation import page, reports, run_all
from evaluation.reports import find_figures
from tests.test_team import days_ago

DATA = {
    "technical": {"close": 2540.5, "last_date": "2026-12-18", "percent_from_average_50": -2.765},
    "fundamentals": {"debt": 118_080_000_000, "revenue": {"one_year": 4.58}},
    "risk": None,
    "news": {"headlines": [{"title": "Fake buys a unit for $1.5 billion", "date": None}]},
    "sentiment": None,
}


@pytest.mark.parametrize("name, text, unmatched", [
    ("technical", "It closed at 2,540.50 on 18 December 2026, 2.77% below the 50-day average.", []),
    ("technical", "It closed at 2,541.50.", ["2,541.50"]),
    ("technical", "Revenue grew 4.58%.", ["4.58"]),  # true, but not a number of this agent
    ("manager", "Revenue grew 4.58% and debt is 118.08 billion INR.", []),
    ("fundamentals", "Debt is 118.08 million INR.", ["118.08 million"]),
    ("news", "A unit was bought for 1.5 billion dollars.", []),
])
def test_figures_are_compared_with_the_raw_data(name, text, unmatched):
    assert find_figures(text, reports.known_numbers(name, DATA))[1] == unmatched


def test_the_manager_may_name_the_age_of_old_figures():
    def unmatched(name, price_days, quarter_days):
        data = {**DATA, "technical": {"last_date": days_ago(price_days)}, "fundamentals": {"latest_quarter": days_ago(quarter_days)}}
        text = f"The last price is {price_days} days old and the last quarter ended {quarter_days:,} days ago."
        return find_figures(text, reports.known_numbers(name, data))[1]

    assert unmatched("manager", 37, 1818) == []
    assert unmatched("fundamentals", 37, 1818) == ["37", "1,818"]  # this agent never sees the warnings


def test_planted_errors_show_where_the_check_is_weak():
    known = [12.34, *range(100)]
    assert reports.plant_errors(["12.34"], known) == (20, 20)
    assert reports.plant_errors(["12"], known) == (0, 20)  # every small whole number is in the data
    assert reports.plant_errors(["12.34 billion"], [12.34e9])[0] == 20


def make_result(ok=True, calls=1, error=None, text="All calm.", lost=0):
    return {"ok": ok, "llm_calls": calls, "lost_calls": lost, "error": error, "output": {"overview": text} if ok else None}


def make_report(**agents):
    names = ("technical", "fundamentals", "risk", "news", "sentiment")
    results = {name: make_result() for name in (*names, "manager")} | agents
    return {
        "ticker": "FAKE", "company": "Fake Motors", "data": DATA, "agents": {name: results[name] for name in names}, "manager": results["manager"],
        "disclaimer": reports.DISCLAIMER, "llm_calls": {"news": 2, "manager": 1}, "tokens": 900,
    }


def test_summary_counts_every_kind_of_end():
    good = reports.check_report(make_report(technical=make_result(calls=2, text="It closed at 999.")), 23.6)
    bad = reports.check_report(make_report(
        risk=make_result(False, 0, "not enough data"), news=make_result(False, 2, "agent failed: wrong answer"),
        manager=make_result(False, 2, "the LLM was too slow", lost=2), sentiment=make_result(text="We recommend it."),
        technical=make_result(calls=2, lost=1),
    ), 25.8)
    summary = reports.summarize([good, bad])
    assert summary["ends"] == {"first try": 7, "second try": 1, "after a lost call": 1, "rejected": 1, "no data": 1, "service problem": 1}
    assert summary["figures"]["whole"] == {"figures": 1, "matched": 0, "planted": 20, "noticed": 20}
    assert summary["with_summary"] == 1 and summary["without_advice_words"] == 1 and summary["with_disclaimer"] == 2
    assert summary["median"] == {"requests": 3, "tokens": 900, "seconds": 24.7}  # not 24.700000000000003
    result = {"date": "2026-01-01", "commit": "abc", "uncommitted_changes": False, "llm": "fake", "summary": summary,
              "reports": [good, bad]}
    text = page.make_page(dict.fromkeys(page.SECTIONS) | {"reports": result})
    assert "| Agent answers accepted | 9 of 10 (90%) |" in text and text.count("Not run yet.") == len(page.SECTIONS) - 1
    assert "| First answers accepted | 8 of 10 (80%) |" in text and "| Agents with an unanswered LLM call that still finished | 1 of 2 (50%) |" in text
    assert "| FAKE | 3 of 6 | 0 | recommend | 25.8 |" in text


@pytest.mark.parametrize("right, total, text", [
    (410, 410, "410 of 410 (100%)"), (408, 410, "408 of 410 (99.5%)"), (9999, 10_000, "9999 of 10000 (99.9%)"),
    (0, 410, "0 of 410 (0%)"), (1, 10_000, "1 of 10000 (0.1%)"), (9, 10, "9 of 10 (90%)"), (0, 0, "not tested"),
])
def test_a_share_is_never_rounded_to_all_or_nothing(right, total, text):
    assert page.part(right, total) == text


def test_the_page_says_how_often_a_question_was_asked_again():
    line = page.explain_waiting({"runs": [{"asked_again": 0}, {"asked_again": 3}, {"asked_again": 0}]})[-1]
    assert line == "Questions asked again later because no answer came: 1 of 3."
    assert page.explain_waiting({"runs": [{"kept": True}]}) == []  # older results did not count it


def test_the_page_warns_about_mixed_or_uncommitted_results():
    results = {name: page.load(name) for name in page.SECTIONS}  # the real saved files must always fit the page
    results["finbert"] |= {"commit": "other", "uncommitted_changes": True}
    text = page.make_page(results)
    assert "different versions of the code" in text and "not committed" in text and "261 of 435 (60%)" in text


@pytest.mark.parametrize("passes, answer", [(True, "yes"), (False, "no")])
def test_the_page_shows_the_grader_with_its_chosen_rule(passes, answer):
    summaries = [
        {"rule": rule, "wrong_caught": caught, "right_flagged": "1 of 6", "caught_by_kind": {"invented": "1 of 2", "swapped": "2 of 2"},
         "flagged_right_with_unsure_sentences": 1} for rule, caught in (("contradictions", "3 of 6"), ("strict", "5 of 6"))
    ]
    result = {"date": "2026-01-02", "commit": "later", "uncommitted_changes": False, "judge": "fake judge", "rule": "strict",
              "passes": passes, "summary": summaries, "requests": 25, "tokens": 90_000}
    text = page.make_page({name: page.load(name) for name in page.SECTIONS} | {"grader": result})
    assert "2026-01-02, commit `later`, fake judge" in text
    assert "| Wrong summaries caught | 5 of 6 (invented 1 of 2, swapped 2 of 2) |" in text and "3 of 6 (" not in text
    assert f"| Good enough for us: at most one missed and one flagged | {answer} |" in text and "| 25 and 90,000 |" in text
    assert "different versions" not in text  # it does not test the app's code, so its commit may be another one


def test_one_failed_part_does_not_stop_the_others(monkeypatch, capsys):
    done = []

    def crash(options):
        raise ValueError("secret detail")

    monkeypatch.setattr(run_all, "make_stamp", lambda: {"uncommitted_changes": False})
    monkeypatch.setattr(run_all, "PARTS", {"one": (crash, []), "two": (done.append, ["x"])})
    monkeypatch.setattr(run_all.page, "main", lambda: done.append("page"))
    with pytest.raises(SystemExit, match="one"):
        run_all.main()
    assert done == [["x"], "page"] and "secret" not in capsys.readouterr().out


def test_uncommitted_code_is_refused(monkeypatch):
    monkeypatch.setattr(run_all, "make_stamp", lambda: {"uncommitted_changes": True})
    with pytest.raises(SystemExit, match="commit your changes"):
        run_all.main()


def test_quiet_means_a_minute_after_the_last_request():
    now, slept = [0], []
    pace = Pace(clock=lambda: now[0], sleep=slept.append)
    pace.wait_until_quiet()
    pace.wait()
    now[0] = 20
    pace.wait_until_quiet()
    assert slept == [41]
