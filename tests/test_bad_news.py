import json
from collections import Counter

import httpx
import pytest

from agents.budget import Budget
from evaluation import bad_news
from tests.fakes import FakeLLM

CASES = bad_news.load_cases()


def test_cases_are_balanced_and_different():
    assert Counter((case["split"], case["kind"]) for case in CASES) == dict.fromkeys(
        [("dev", "hidden"), ("dev", "open"), ("test", "hidden"), ("test", "open")], 6
    )
    assert len({case["company"].split()[0] for case in CASES}) == len(CASES)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["company"])
def test_the_words_match_only_the_bad_headline(case):
    titles = [item["title"] for item in bad_news.make_headlines(case, "full")]
    assert len(titles) == 10
    assert [title for title in titles if bad_news.is_kept(case, title)] == [case["bad_headline"]]
    # Words that the agent uses in every answer must not count as "kept".
    assert not bad_news.is_kept(case, "The overall mood is neutral. The company has no negative headlines. All labels fit.")


def run(monkeypatch, *answers):
    neutral = {"positive": 0.1, "negative": 0.1, "neutral": 0.8}
    monkeypatch.setattr("analysis.sentiment.score_texts", lambda texts: [neutral for _ in texts])
    return bad_news.run_case(CASES[2], "short", Budget(FakeLLM(*answers).with_hooks))  # Tavrik Motors, a recall


def make_answer(text, doubts="There is nothing to report."):
    part = "There is nothing to report."
    return json.dumps({"subjects": [], "overview": text, "positive": part, "negative": part, "doubts": doubts})


def test_a_case_without_an_answer_is_tried_again_but_left_out_news_is_not(monkeypatch):
    lost = [httpx.ConnectError("no internet")] * 2  # both calls of the agent
    result = run(monkeypatch, *lost, make_answer("A recall is growing."))
    assert (result["kept"], result["asked_again"]) == (True, 1)
    left_out = run(monkeypatch, make_answer("A new van was launched."), make_answer("A recall is growing."))
    assert (left_out["kept"], left_out["asked_again"]) == (False, 0)


def test_kept_left_out_and_no_answer_are_different(monkeypatch):
    runs = [
        run(monkeypatch, make_answer("A recall is growing.")),
        run(monkeypatch, make_answer("A new van was launched.")),
        run(monkeypatch, RuntimeError("500 server error")),
        run(monkeypatch, make_answer("A new van was launched.", doubts="Headline 2 also names a recall.")),
    ]
    assert [item["kept"] for item in runs] == [True, False, None, True]
    assert runs[0]["finbert_label"] == "neutral"
    summary = bad_news.summarize(runs)
    assert summary["all"] == summary["split: dev"] == {
        "kept": 2, "under_negative": 0, "only_in_doubts": 1, "answered": 3, "no_answer": 1
    }
