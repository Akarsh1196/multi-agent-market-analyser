import json

import httpx
import pytest

from agents import llm
from agents.budget import Budget, LimitReached
from agents.runner import Job, run_job
from agents.schemas import RiskOutput

GOOD = json.dumps(dict.fromkeys(["overview", "volatility", "drawdown", "beta"], "No figures here."))


def make_budget(**limits):
    """make_llm only returns the function that spends one call."""
    return Budget(lambda on_request, on_tokens: on_request, **limits)


def test_other_agents_cannot_use_the_calls_of_the_manager():
    budget = make_budget(max_calls=4)
    news, manager = budget.llm("news"), budget.llm("manager")
    news(), news()
    with pytest.raises(LimitReached):
        news()
    manager(), manager()
    with pytest.raises(LimitReached):
        manager()
    assert budget.calls == {"news": 2, "manager": 2}  # blocked requests are not counted


@pytest.fixture
def internet(monkeypatch):
    """Real CrewAI and Google code with a fake network. Returns the list of answers to give."""
    answers = []

    def send(self, request):
        status, text = answers.pop(0)
        body = {"error": {"code": status, "message": "quota", "status": "RESOURCE_EXHAUSTED"}}
        if status == 200:
            body = {
                "candidates": [{"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 70, "candidatesTokenCount": 30, "totalTokenCount": 100},
            }
        return httpx.Response(status, json=body, request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", send)
    monkeypatch.setattr("crewai.llms.retry._LLM_RATE_LIMIT_INITIAL_DELAY_SECONDS", 0)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setattr(llm, "ENV_FILE", "no-such-file")
    return answers


def run(budget):
    return run_job(Job("risk", "role", "goal", "task", RiskOutput), budget.llm("risk"))


def test_real_requests_and_tokens_are_counted(internet):
    internet += [(200, "not json"), (200, GOOD)]
    budget = Budget(llm.get_llm)
    assert run(budget)["ok"] and budget.calls == {"risk": 2} and budget.tokens == 200


def test_requests_that_crewai_repeats_are_counted(internet):
    internet += [(429, "")] * 3
    budget = Budget(llm.get_llm)
    answer = run(budget)
    assert "usage limit" in answer["error"] and answer["llm_calls"] == 1  # our code sees one try
    assert budget.calls == {"risk": 3}  # but three requests were sent


@pytest.mark.parametrize("limits", [{"max_calls": 3}, {"max_tokens": 100}])
def test_nothing_is_sent_after_the_limit(internet, limits):
    internet += [(200, "not json"), (200, GOOD)]
    budget = Budget(llm.get_llm, **limits)
    assert run(budget)["error"] == "this report used all its LLM calls"
    assert len(internet) == 1 and budget.calls == {"risk": 1}
