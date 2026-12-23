import re

import httpx
import pytest
from langsmith.utils import tracing_is_enabled

from agents import graph, manager_agent, team
from agents.runner import make_failure
from tests.fakes import FakeLLM
from tests.test_manager_agent import DATA, RESULTS, make_answer

FAILED = {"ok": False, "error": "no internet", "source": "Fake", "fetched_at": "now", "data": None}
NAMES = list(team.RUNNERS)


@pytest.fixture
def fake_team(monkeypatch):
    """Fundamentals, risk and news work. Technical and sentiment have no data. A test can change the results."""
    data = {name: DATA.get(name, FAILED) for name in NAMES}
    results = {name: RESULTS.get(name) or make_failure(name, "no internet") for name in NAMES}
    monkeypatch.setattr(team, "collect_data", lambda ticker, company: data)
    monkeypatch.setattr(manager_agent, "collect_data", lambda ticker, company: data)
    monkeypatch.setattr(team, "RUNNERS", {name: lambda company, data, llm, name=name: results[name] for name in NAMES})
    return results


def run(build_report, *answers):
    llm, seen = FakeLLM(*answers), []
    report = build_report("FAKE.NS", "Fake Motors", llm.with_hooks, lambda result: seen.append(result["agent"]),
                          lambda data: seen.append("data"))
    return report, llm, seen


@pytest.mark.parametrize(
    "answers",
    [
        [make_answer()],
        [make_answer("It will double to 77%."), make_answer()],
        [make_answer("It will double to 77%.")] * 2,
        [httpx.ReadTimeout("slow"), make_answer()],
        [RuntimeError("other error")],  # not a rate limit: CrewAI would repeat that call by itself
    ],
    ids=["good", "good after a retry", "bad twice", "good after a lost call", "other error"],
)
def test_both_versions_give_the_same_report_and_prompts(fake_team, answers):
    first, first_llm, _ = run(manager_agent.build_report, *answers)
    second, second_llm, _ = run(graph.build_report, *answers)
    assert first == second and list(first["agents"]) == list(second["agents"]) == NAMES
    without_marker = [[re.sub(r"DATA-\w+", "DATA", prompt) for prompt in llm.prompts]
                      for llm in (first_llm, second_llm)]
    assert without_marker[0] == without_marker[1]
    assert first["llm_calls"] == second["llm_calls"] == {"manager": len(answers)}


@pytest.mark.parametrize("build_report", [manager_agent.build_report, graph.build_report])
def test_progress_shows_the_data_first_then_every_agent_and_the_manager_last(fake_team, build_report):
    _, _, seen = run(build_report, make_answer("It will double to 77%."), make_answer())
    assert seen[0] == "data" and sorted(seen[1:-1]) == sorted(NAMES) and seen[-1] == "manager"


def test_manager_is_not_called_when_too_few_agents_worked(fake_team):
    for name in ("risk", "news"):
        fake_team[name] = make_failure(name, "no internet")
    report, llm, _ = run(graph.build_report)
    assert "fewer than 2 agents" in report["manager"]["error"] and llm.prompts == []


def test_one_crash_does_not_stop_the_graph(fake_team, monkeypatch):
    def crash(company, data, llm):
        raise ValueError("secret detail")

    monkeypatch.setitem(team.RUNNERS, "risk", crash)
    report, _, _ = run(graph.build_report, make_answer())
    assert report["manager"]["ok"] and report["agents"]["risk"]["error"] == "agent failed (ValueError)"


def test_langsmith_tracing_is_off():
    assert not tracing_is_enabled()
