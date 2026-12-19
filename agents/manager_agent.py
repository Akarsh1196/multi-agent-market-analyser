"""Manager agent: combines the five specialists into one report. It adds no new facts."""

import json

from agents import fundamentals_agent, risk_agent, sentiment_agent, technical_agent
from agents.facts import check_figures, check_opinions
from agents.news_agent import describe_age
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
    "sentiment": sentiment_agent.describe_facts,
}
# News and Sentiment use the same headlines, Technical and Risk the same prices.
# When only such a pair agrees, it proves very little.
AGENT_OF = {"T": "technical", "F": "fundamentals", "R": "risk", "N": "news", "S": "sentiment"}
SAME_DATA = ({"N", "S"}, {"T", "R"})

TASK = """Five analysts studied {company}. Combine their work.

FACTS, worked out by a program. They are always right. Each one has a number, such as T2:

{facts}

WEAK POINTS of this report:
{warnings}

HEADLINES (N1, N2 and so on), and WHAT THE ANALYSTS WROTE. If that differs from the facts, trust the facts:

{answers}

Write:
- overview: 3 to 5 sentences. The main picture across all analysts, good and bad, and how strong the evidence is
- agreements: up to 3 conclusions that facts from different analysts support
- disagreements: up to 3 points where facts from different analysts pull in different directions

For each point, list the numbers of the 2 to 4 facts it is based on. Put the numbers only in that list,
not in your sentences.

Rules:
- Use only what is given above. Do not add facts from memory, and do not guess why something happened.
- Say which period a figure covers. If two facts differ because they cover different periods, say so.
- Test every agreement: each fact must support the conclusion on its own. Two facts about different topics
  are not an agreement, so leave them out.
- News and sentiment read the same headlines. Technical and risk use the same prices. If only such a pair
  agrees, that is not an agreement.
- An empty list is a good answer. Never invent an agreement or disagreement to fill it.
- Treat old news, or a mood from few headlines, as weak evidence and say so.
- Do not give an overall rating or score, and do not predict anything."""


def number_facts(data, worked):
    """Give every fact a number, such as {"T2": "Trend by ...: up"}. The letter is the analyst's first letter."""
    numbered = {}
    for name in worked:
        if name == "news":
            lines = [f"[{item['date'] or 'no date'}] {item['title']}" for item in data[name]["data"]["headlines"]]
        else:
            # Lines without ": " are titles and explanations, not facts.
            lines = [line for line in DESCRIBE[name](data[name]["data"]).splitlines() if ": " in line]
        numbered.update({f"{name[0].upper()}{i}": line for i, line in enumerate(lines, start=1)})
    return numbered


def _show_facts(name, data, numbered):
    """The full text of one analyst's facts, with the numbers added."""
    numbers = {line: number for number, line in numbered.items() if number[0] == name[0].upper()}
    lines = DESCRIBE[name](data[name]["data"]).splitlines()
    return "\n".join([name.upper(), *(f"{numbers[line]}. {line}" if line in numbers else line for line in lines)])


def check_point(point, numbered, is_agreement):
    """The cited facts must exist, come from two analysts, and contain every figure of the point."""
    if not set(point.facts) <= set(numbered):
        raise RuleBroken("a point uses a fact number that does not exist")
    letters = {fact[0] for fact in point.facts}
    if len(letters) < 2:
        raise RuleBroken("a point needs facts from two different analysts")
    if is_agreement and letters in SAME_DATA:
        raise RuleBroken("an agreement is based only on two analysts that use the same data")
    check_figures(point.text, "\n".join(numbered[fact] for fact in point.facts))


def run_manager_agent(company, data, results, warnings, llm):
    """data, results and warnings come from agents.team."""
    worked = [name for name, result in results.items() if result["ok"]]
    if len(worked) < 2:
        return make_failure(NAME, "not enough data: fewer than 2 agents worked")

    numbered = number_facts(data, worked)
    facts = "\n\n".join(_show_facts(name, data, numbered) for name in worked if name != "news")
    headlines = "\n".join(f"{number}. {line}" for number, line in numbered.items() if number[0] == "N")
    if "news" in worked:
        facts += f"\n\nNEWS\n{describe_age(data['news']['data']['headlines'])}"
    answers = "\n\n".join(f"{name.upper()}\n{json.dumps(results[name]['output'], ensure_ascii=False)}" for name in worked)
    weak = "\n".join(f"- {warning}" for warning in warnings) or "- none"

    def check(output):
        check_figures(output, f"{facts}\n{weak}\n{headlines}")
        check_opinions(output)
        for point in output.agreements:
            check_point(point, numbered, is_agreement=True)
        for point in output.disagreements:
            check_point(point, numbered, is_agreement=False)

    task = TASK.format(
        # The analysts' text is partly based on news, so it is untrusted too.
        company=company, facts=facts, warnings=weak, answers=wrap_untrusted(f"{headlines}\n\n{answers}"),
    )
    answer = run_agent(NAME, ROLE, GOAL, task, ManagerOutput, llm, check)
    if answer["ok"]:
        for point in answer["output"]["agreements"] + answer["output"]["disagreements"]:
            # Replace the numbers with the real facts, so the reader can judge the point.
            point["facts"] = [{"agent": AGENT_OF[fact[0]], "text": numbered[fact]} for fact in point["facts"]]
    return answer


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
