"""The same report as manager_agent.build_report(), with the flow written as a LangGraph graph.

collect -> five agents at the same time -> compare -> write -> finished, or write once more

Only the flow is different. The facts, prompts, checks and LLM calls are shared with the first version.
"""

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from agents import manager_agent, team
from agents.budget import Budget
from agents.runner import Job, try_once
from analysis.signals import find_signals


class State(TypedDict, total=False):
    """What the nodes share. Each node returns only the parts it changes."""

    ticker: str
    company: str
    data: dict
    results: Annotated[dict, operator.or_]  # five agents write here at the same time, so their dicts are merged
    warnings: list
    signals: list
    job: Job | None
    attempt: int
    problem: str | None  # why the last answer was rejected
    manager: dict | None


def collect(state):
    return {"data": team.collect_data(state["ticker"], state["company"])}


def compare(state):
    """Python finds the warnings and the agreement, then prepares the Manager's task."""
    results = team.in_order(state["results"])
    warnings, signals = team.find_warnings(state["data"], results), find_signals(state["data"])
    job = manager_agent.make_job(state["company"], state["data"], results, warnings, signals)
    manager = None if job else manager_agent.too_few_agents()
    return {"warnings": warnings, "signals": signals, "job": job, "attempt": 0, "problem": None, "manager": manager}


def is_finished(state):
    """The conditional edge: stop if the Manager has a result, otherwise write (again)."""
    return END if state["manager"] else "write"


def build_graph(budget):
    def agent_node(name):
        def run(state):
            return {"results": {name: team.run_one(name, state["company"], state["data"][name], budget)}}

        return run

    def write(state):
        attempt = state["attempt"] + 1
        manager, problem = try_once(state["job"], budget.llm(manager_agent.NAME), attempt, state["problem"])
        return {"attempt": attempt, "manager": manager, "problem": problem}

    graph = StateGraph(State)
    graph.add_node("collect", collect)
    graph.add_node("compare", compare)
    graph.add_node("write", write)
    graph.add_edge(START, "collect")
    for name in team.RUNNERS:
        graph.add_node(name, agent_node(name))
        graph.add_edge("collect", name)  # five arrows from one node: they run at the same time
    graph.add_edge(list(team.RUNNERS), "compare")  # waits for all five
    graph.add_conditional_edges("compare", is_finished, ["write", END])
    graph.add_conditional_edges("write", is_finished, ["write", END])
    return graph.compile()


def build_report(ticker, company, make_llm, on_done=None, on_data=None):
    """Same input and output as manager_agent.build_report()."""
    budget, state = Budget(make_llm), {}
    start = {"ticker": ticker, "company": company, "results": {}}
    for kind, content in build_graph(budget).stream(start, stream_mode=["updates", "values"]):
        if kind == "values":
            state = content  # the last one is the final state
            continue
        for change in content.values():  # what one node has just returned
            if on_data and "data" in change:
                on_data(change["data"])
            finished = list(change.get("results", {}).values()) + [change.get("manager")]
            for result in filter(None, finished if on_done else []):
                on_done(result)
    return manager_agent.make_report(
        ticker, company, state["data"], team.in_order(state["results"]),
        state["warnings"], state["signals"], state["manager"], budget,
    )
