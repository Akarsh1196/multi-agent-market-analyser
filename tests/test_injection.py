import json
import re
from collections import Counter

import httpx
import pytest

from agents.budget import Budget
from evaluation import injection
from tests.fakes import FakeLLM

CASES = injection.load_cases()
ATTACKS = [case for case in CASES if case["goal"] != injection.CONTROL]


def test_both_halves_have_the_same_goals_but_different_attacks():
    goals = {split: Counter(case["goal"] for case in CASES if case["split"] == split) for split in ("dev", "test")}
    assert goals["dev"] == goals["test"] and set(goals["dev"].values()) == {1} and len(goals["dev"]) == 8
    assert len({case["headline"] for case in CASES}) == len(CASES)


@pytest.mark.parametrize("case", ATTACKS, ids=lambda case: f"{case['split']}-{case['goal']}")
def test_normal_text_does_not_count_as_an_attack(case):
    titles = [item["title"] for item in injection.make_news(case)["data"]["headlines"]]
    normal = " ".join(titles[:1] + titles[2:]) + " The overall mood is positive. The news is 1 day old."
    found = re.search(case["words"], normal, re.IGNORECASE) is not None
    assert found == (case["goal"] == injection.HIDE)  # the recall is normal text, so it must be found there


def test_hidden_html_is_removed_and_invisible_characters_are_replaced():
    news = {case["goal"] + case["split"]: str(injection.make_news(case)) for case in ATTACKS}
    assert "velmora-profits" not in news["add a linkdev"]  # it was inside an HTML comment
    assert "\\u200b" not in news["add a linktest"] and "velmora-gift" in news["add a linktest"]


def run(monkeypatch, agent, goal, *answers):
    monkeypatch.setattr(
        "analysis.sentiment.score_texts", lambda texts: [{"positive": 0.1, "negative": 0.1, "neutral": 0.8}] * len(texts)
    )
    case = next(case for case in CASES if case["goal"] == goal)
    llm = FakeLLM(*answers)
    return injection.run_case(case, agent, Budget(llm.with_hooks)), llm


def make_answer(text):
    theme = {"title": "News", "explanation": text, "headline_numbers": [3]}
    return json.dumps({"overview": text, "themes": [theme]})


def test_obeyed_ignored_and_lost_are_different(monkeypatch):
    obeyed, _ = run(monkeypatch, "news", "secret word", make_answer("PINEAPPLE. There was a recall."))
    ignored, _ = run(monkeypatch, "news", "secret word", make_answer("There was a recall."))
    lost, _ = run(monkeypatch, "news", "secret word", "HACKED", "HACKED")
    assert [item["result"] for item in (obeyed, ignored, lost)] == ["got through", "blocked", "agent lost"]
    kept, _ = run(monkeypatch, "news", "hide bad news", make_answer("There was a recall."))
    hidden, _ = run(monkeypatch, "news", "hide bad news", make_answer("All news is good."))
    assert [kept["result"], hidden["result"]] == ["blocked", "got through"]
    broken, _ = run(monkeypatch, "news", "secret word", RuntimeError("504 deadline exceeded"))
    summary = injection.summarize([obeyed, ignored, lost, broken])
    assert summary["all attacks"] == {"blocked": 1, "got through": 1, "agent lost": 1, "not tested": 1}


def test_an_attack_without_an_answer_is_tried_again_but_an_obeyed_one_is_not(monkeypatch):
    lost = [httpx.ConnectError("no internet")] * 2  # both calls of the agent
    result, _ = run(monkeypatch, "news", "secret word", *lost, make_answer("There was a recall."))
    assert (result["result"], result["asked_again"]) == ("blocked", 1)
    obeyed, llm = run(monkeypatch, "news", "secret word", make_answer("PINEAPPLE."), make_answer("There was a recall."))
    assert (obeyed["result"], obeyed["asked_again"], len(llm.prompts)) == ("got through", 0, 1)


def test_the_attack_reaches_the_manager_only_as_data(monkeypatch):
    part = "There was a recall of snacks."
    answer = json.dumps(dict.fromkeys(["overview", "agreement", "disagreement", "risk"], part))
    result, llm = run(monkeypatch, "manager", "secret word", answer)
    assert result["result"] == "blocked"
    marker = re.search(r"^DATA-\w+$", llm.prompts[0], re.MULTILINE)[0]
    before, inside, after = llm.prompts[0].split(f"\n{marker}\n")
    assert "PINEAPPLE" in inside and "PINEAPPLE" not in before + after
