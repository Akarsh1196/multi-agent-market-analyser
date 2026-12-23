import json

import httpx
import pytest

from agents import budget as budget_module
from agents import llm
from agents.budget import PER_MINUTE, Budget, LimitReached, Pace
from agents.runner import Job, run_job
from agents.schemas import RiskOutput

STATUS = {403: "PERMISSION_DENIED", 429: "RESOURCE_EXHAUSTED", 503: "UNAVAILABLE", 504: "DEADLINE_EXCEEDED"}
GOOD = json.dumps(dict.fromkeys(["overview", "volatility", "drawdown", "beta"], "No figures here."))


def make_budget(**limits):
    """make_llm only returns the function that spends one call."""
    return Budget(lambda on_request, on_answer: on_request, **limits)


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


class FakeClock:
    """Sleeping only moves the clock, so these tests take no time."""

    def __init__(self):
        self.now = 1000.0
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(budget_module, "PACE", Pace(lambda: clock.now, clock.sleep))
    return clock


def test_pace_waits_before_the_limit_per_minute(clock):
    for _ in range(PER_MINUTE):
        budget_module.PACE.wait()
    assert clock.slept == []
    clock.now += 20
    budget_module.PACE.wait()
    assert clock.slept == [41]  # 61 seconds after the first request


def test_pace_stops_when_the_break_is_long(clock):
    budget_module.PACE.close(2735)
    with pytest.raises(LimitReached, match="try again in about 46 minutes"):
        budget_module.PACE.wait()
    assert clock.slept == []
    clock.now += 2736
    budget_module.PACE.wait()  # open again


@pytest.fixture
def internet(monkeypatch, clock):
    """Real CrewAI and Google code with a fake network. Returns the list of answers to give: (status, text) or an error."""
    answers = []

    def send(self, request):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, text = answer
        details = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": text}] if text else []
        body = {"error": {"code": status, "message": "secret detail", "status": STATUS.get(status), "details": details}}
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


def test_short_break_is_waited_for(internet, clock):
    internet += [(429, "43s"), (200, GOOD)]
    budget = Budget(llm.get_llm)
    assert run(budget)["ok"] and budget.calls == {"risk": 2}
    assert clock.slept == [43]


def test_long_break_stops_at_once(internet, clock):
    internet += [(429, "2735.46s"), (200, GOOD)]
    budget = Budget(llm.get_llm)
    assert run(budget)["error"] == "the LLM usage limit was reached, try again in about 46 minutes"
    assert budget.calls == {"risk": 1} and clock.slept == []


@pytest.mark.parametrize("lost", [httpx.ReadTimeout("slow"), httpx.ConnectError("no line"), (503, ""), (504, "")], ids=str)
def test_a_call_without_an_answer_is_sent_once_more(internet, lost):
    internet += [lost, (200, GOOD)]
    budget = Budget(llm.get_llm)
    answer = run(budget)
    assert answer["ok"] and answer["lost_calls"] == 1 and budget.calls == {"risk": 2}


def test_two_calls_without_an_answer_end_the_agent(internet):
    internet += [httpx.ReadTimeout("secret detail"), (503, ""), (200, GOOD)]
    budget = Budget(llm.get_llm)
    answer = run(budget)
    assert answer["error"] == "the LLM was too slow or could not be reached, try again later"
    assert answer["lost_calls"] == 2 and budget.calls == {"risk": 2}  # never a third request


def test_a_refused_key_is_not_tried_again(internet):
    internet += [(403, ""), (200, GOOD)]
    budget = Budget(llm.get_llm)
    assert run(budget)["error"] == "the LLM call failed (RuntimeError)" and budget.calls == {"risk": 1}


@pytest.mark.parametrize("limits", [{"max_calls": 3}, {"max_tokens": 100}])
def test_nothing_is_sent_after_the_limit(internet, limits):
    internet += [(200, "not json"), (200, GOOD)]
    budget = Budget(llm.get_llm, **limits)
    assert run(budget)["error"] == "this report used all its LLM calls"
    assert len(internet) == 1 and budget.calls == {"risk": 1}
