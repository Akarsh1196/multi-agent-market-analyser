import json

import httpx
import pytest
from pydantic import BaseModel

from agents.runner import _find_json, RuleBroken, run_agent
from tests.fakes import FakeLLM


class Answer(BaseModel):
    mood: str


def run(llm, check=None):
    return run_agent("test", "Tester", "Test things", "Say something", Answer, llm, check)


@pytest.mark.parametrize("text", ['{"mood": "calm"}', '```json\n{"mood": "calm"}\n```', 'Sure! {"mood": "calm"}'])
def test_good_answer_needs_one_call(text):
    answer = run(FakeLLM(text))
    assert answer["ok"] and answer["output"] == {"mood": "calm"} and answer["llm_calls"] == 1


def test_bad_structure_is_retried_once_without_repeating_the_bad_text():
    llm = FakeLLM("EVIL TEXT", '{"mood": "calm"}')
    answer = run(llm)
    assert answer["ok"] and (answer["llm_calls"], answer["lost_calls"]) == (2, 0)
    assert "wrong answer structure" in llm.prompts[1] and "EVIL TEXT" not in llm.prompts[1]


def test_two_bad_answers_mark_the_agent_as_failed():
    llm = FakeLLM("no json", '{"wrong": 1}', '{"mood": "calm"}')
    answer = run(llm)
    assert answer["ok"] is False and "agent failed" in answer["error"]
    assert len(llm.prompts) == 2  # never a third call


def test_a_call_without_an_answer_repeats_the_same_question():
    llm = FakeLLM(httpx.ReadTimeout("slow"), '{"mood": "calm"}')
    answer = run(llm)
    assert answer["ok"] and (answer["llm_calls"], answer["lost_calls"]) == (2, 1)
    assert llm.prompts[0] == llm.prompts[1]  # there is nothing to fix


@pytest.mark.parametrize("answers, error", [
    ([httpx.ReadTimeout("slow"), "no json"], "agent failed"), (["no json", httpx.ReadTimeout("slow")], "the LLM was too slow"),
])
def test_a_call_without_an_answer_counts_as_a_try(answers, error):
    llm = FakeLLM(*answers, '{"mood": "calm"}')
    answer = run(llm)
    assert answer["error"].startswith(error) and (answer["llm_calls"], answer["lost_calls"]) == (2, 1)


def test_structure_problems_name_the_reason():
    assert "(missing)" in run(FakeLLM("{}", "{}"))["error"]
    assert "(json_invalid)" in run(FakeLLM("no json", "no json"))["error"]


def test_extra_check_tells_the_llm_what_to_fix():
    def reject(output):
        raise RuleBroken("mood must be happy")

    llm = FakeLLM('{"mood": "a"}', '{"mood": "b"}')
    assert run(llm, reject)["error"] == "agent failed: mood must be happy"
    assert "mood must be happy" in llm.prompts[1]


def test_every_task_gets_the_shared_rules():
    llm = FakeLLM('{"mood": "calm"}')
    run(llm)
    assert "Never tell the reader to buy, sell or hold" in llm.prompts[0]


@pytest.mark.parametrize(
    "error, message",
    [
        (RuntimeError("429 RESOURCE_EXHAUSTED for project secret-123"), "usage limit"),
        (RuntimeError("API key not valid: secret-123"), "API key"),
        (ConnectionError("secret-123"), "call failed"),
    ],
)
def test_llm_problems_become_short_messages(error, message):
    answer = run(FakeLLM(error))
    assert answer["ok"] is False and message in answer["error"] and "secret" not in answer["error"]


@pytest.mark.parametrize(
    "answer, fixed",
    [
        ('{"a": "x",\n}', {"a": "x"}),
        ('```json\n{"a": "x",}\n```', {"a": "x"}),
        ('{"a": ["x",\n ],\n "b": 1}', {"a": ["x"], "b": 1}),
        ('{"a": "one, } two, ] three"}', {"a": "one, } two, ] three"}),  # sentences are never changed
    ],
)
def test_extra_commas_are_removed(answer, fixed):
    assert json.loads(_find_json(answer)) == fixed
