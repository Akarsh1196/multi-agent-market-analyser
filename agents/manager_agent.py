"""Manager agent: combines the five specialists into one report. It adds no new facts."""

import json

from agents import fundamentals_agent, risk_agent, sentiment_agent, technical_agent
from agents.facts import check_figures, check_opinions
from agents.news_agent import describe_age, format_headlines
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import ManagerOutput
from agents.team import collect_data, find_warnings, run_team
from tools.text import wrap_untrusted

NAME = "manager"
ROLE = "Research manager"
GOAL = "Combine the work of five analysts into one honest summary for someone who is new to investing"
DISCLAIMER = "For research and learning only. Not financial advice."

DESCRIBE = {
    "technical": technical_agent.describe_facts,
    "fundamentals": fundamentals_agent.describe_facts,
    "risk": risk_agent.describe_facts,
    "news": lambda data: describe_age(data["headlines"]),
    "sentiment": sentiment_agent.describe_facts,
}
# These pairs use the same data, so when only they agree, it proves very little.
SAME_DATA = ({"news", "sentiment"}, {"technical", "risk"})

TASK = """Five analysts studied {company}. Combine their work.

FACTS, worked out by a program. They are always right:

{facts}

WEAK POINTS of this report:
{warnings}

WHAT THE ANALYSTS WROTE. If it differs from the facts, trust the facts:

{answers}

Write:
- overview: 3 to 5 sentences. The main picture across all analysts, good and bad, and how strong the evidence is
- agreements: up to 3 points where facts from different analysts support the same conclusion
- disagreements: up to 3 points where facts from different analysts pull in different directions

For each point, list the analysts it is based on: {names}.

Rules:
- Use only what is given above. Do not add facts from memory, and do not guess why something happened.
- Say which period a figure covers. If two facts differ because they cover different periods, say so.
- News and sentiment read the same headlines. Technical and risk use the same prices. If only such a pair
  agrees, that is not an agreement.
- If there is no real agreement or disagreement, return an empty list. Do not invent one.
- Treat old news, or a mood from few headlines, as weak evidence and say so.
- Do not give an overall rating or score, and do not predict anything."""


def run_manager_agent(company, data, results, warnings, llm):
    """data, results and warnings come from agents.team."""
    worked = [name for name, result in results.items() if result["ok"]]
    if len(worked) < 2:
        return make_failure(NAME, "not enough data: fewer than 2 agents worked")

    facts = "\n\n".join(f"{name.upper()}\n{DESCRIBE[name](data[name]['data'])}" for name in worked)
    answers = "\n\n".join(f"{name.upper()}\n{json.dumps(results[name]['output'], ensure_ascii=False)}" for name in worked)
    weak = "\n".join(f"- {warning}" for warning in warnings) or "- none"
    headlines = format_headlines(data["news"]["data"]["headlines"]) if "news" in worked else ""

    def check(output):
        check_figures(output, f"{facts}\n{weak}\n{headlines}")
        check_opinions(output)
        for point in output.agreements + output.disagreements:
            if not set(point.agents) <= set(worked):
                raise RuleBroken("a point names an analyst that did not run")
            if len(set(point.agents)) < 2:
                raise RuleBroken("a point needs two different analysts")
        if any(set(point.agents) in SAME_DATA for point in output.agreements):
            raise RuleBroken("an agreement is based only on two analysts that use the same data")

    task = TASK.format(
        # The analysts' text is partly based on news, so it is untrusted too.
        company=company, facts=facts, warnings=weak, answers=wrap_untrusted(answers), names=", ".join(worked),
    )
    return run_agent(NAME, ROLE, GOAL, task, ManagerOutput, llm, check)


def build_report(ticker, company, make_llm, on_done=None):
    """The whole flow: data, five agents at the same time, then the Manager."""
    data = collect_data(ticker, company)
    results = run_team(company, data, make_llm, on_done)
    warnings = find_warnings(data, results)
    manager = run_manager_agent(company, data, results, warnings, make_llm())
    if on_done:
        on_done(manager)
    return {
        "ticker": ticker,
        "company": company,
        "manager": manager,
        "agents": results,
        "warnings": warnings,
        "sources": {name: {key: item[key] for key in ("source", "fetched_at")} for name, item in data.items()},
        "headlines": data["news"]["data"]["headlines"] if data["news"]["ok"] else [],
        "llm_calls": manager["llm_calls"] + sum(result["llm_calls"] for result in results.values()),
        "disclaimer": DISCLAIMER,
    }
