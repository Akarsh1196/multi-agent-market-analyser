"""Manager agent: combines the five specialists into one report. It adds no new facts.

Python decides where the areas agree and disagree (analysis/signals.py). The LLM only explains it,
because in tests it often invented agreements when it had to find them itself.
"""

import json

from agents import fundamentals_agent, risk_agent, sentiment_agent, technical_agent
from agents.budget import Budget
from agents.facts import check_figures, check_opinions
from agents.news_agent import describe_age, format_headlines
from agents.runner import Job, make_failure, run_job
from agents.schemas import ManagerOutput
from agents.team import collect_data, find_warnings, run_team
from analysis.signals import describe_signals, find_signals
from tools.text import wrap_untrusted

NAME = "manager"
ROLE = "Research manager"
GOAL = "Combine the work of five AI agents into one honest summary for someone who is new to investing"
DISCLAIMER = "For research and learning only. Not financial advice."

DESCRIBE = {
    "technical": technical_agent.describe_facts,
    "fundamentals": fundamentals_agent.describe_facts,
    "risk": risk_agent.describe_facts,
    "news": lambda data: describe_age(data["headlines"]),
    "sentiment": sentiment_agent.describe_facts,
}

TASK = """Five AI agents studied {company}. Combine their work.

FACTS, worked out by a program. They are always right:

{facts}

COMPARISON, also worked out by a program:
{comparison}

WEAK POINTS of this report:
{warnings}

WHAT THE AGENTS WROTE. If it differs from the facts, trust the facts:

{answers}

Write four parts:
- overview: 3 to 5 sentences. The main picture, good and bad, and how strong the evidence is
- agreement: 1 to 3 sentences. Explain the "They agree" line of the comparison, with the facts behind it
- disagreement: 1 to 3 sentences. Explain the "They disagree" and "No clear direction" lines, with the facts behind them
- risk: {risk_part}

Rules:
- Use only what is given above. Do not add facts from memory, and do not guess why something happened.
- The agents are programs, not people. Write "the agents" or "the areas" for them, never "analysts".
- Follow the comparison exactly. If it found none, say so in plain words. Do not look for others.
- The areas cover different periods: the trend covers months, growth covers a quarter and a year, and the mood
  covers recent headlines. Say which period a figure covers.
- If a fact shows a year without a rise, do not call the growth consistent.
- If growth was slower than the average, say so in the overview with the word "slower", and name revenue or profit.
- If the company made a loss, say so in the overview with the word "loss", and for which period. Do not say that
  profit grew in that period.
- Call evidence weak only where the comparison does.
- For bumpiness use volatility and max drawdown, and leave beta to the Risk agent.
- If an agent could not run, say that this part is missing. Do not fill it with guesses.
- The directions describe the past. Do not call them an outlook or a sign of what comes next.
- Do not give an overall rating or score, and do not predict anything."""

RISK_PART = (
    "2 or 3 sentences. How bumpy the price was in the past, compared with the market if that is given. "
    "Then the biggest fall with its start and end dates (day, month and year), and what the market did on those same dates"
)
# Without this, the LLM filled the empty part with price levels from the Technical agent.
NO_RISK_PART = 'write exactly "This part is missing, because the Risk agent could not run." and nothing else'


def make_job(company, data, results, warnings, signals):
    """The Manager's task and its checks. None if too few agents worked.

    data, results and warnings come from agents.team, signals from analysis.signals.
    """
    worked = [name for name, result in results.items() if result["ok"]]
    if len(worked) < 2:
        return None

    facts = "\n\n".join(f"{name.upper()}\n{DESCRIBE[name](data[name]['data'])}" for name in worked)
    comparison = "\n".join(describe_signals(signals))
    weak = "\n".join(f"- {warning}" for warning in warnings) or "- none"
    answers = "\n\n".join(f"{name.upper()}\n{json.dumps(results[name]['output'], ensure_ascii=False)}" for name in worked)
    headlines = format_headlines(data["news"]["data"]["headlines"]) if "news" in worked else ""

    def check(output):
        source = "\n".join([facts, comparison, weak, headlines])
        check_figures(output, source, company)
        check_opinions(output)
        fundamentals_agent.check_totals(output, f"{company}\n{source}")
        if data["fundamentals"]["ok"]:  # the comparison shows a loss or a slowdown even if that agent failed
            fundamentals_agent.check_company_facts(output, data["fundamentals"]["data"])

    task = TASK.format(
        # The agents' text is partly based on news, so it is untrusted too.
        company=company, facts=facts, comparison=comparison, warnings=weak, answers=wrap_untrusted(answers),
        risk_part=RISK_PART if "risk" in worked else NO_RISK_PART,
    )
    return Job(NAME, ROLE, GOAL, task, ManagerOutput, check)


def too_few_agents():
    return make_failure(NAME, "not enough data: fewer than 2 agents worked")


def run_manager_agent(company, data, results, warnings, signals, llm):
    job = make_job(company, data, results, warnings, signals)
    return run_job(job, llm) if job else too_few_agents()


def build_report(ticker, company, make_llm, on_done=None, on_data=None, collect=None):
    """The whole flow: data, five agents at the same time, then the Manager.

    on_data(data) is called when all data is fetched, on_done(result) after each agent.
    collect(ticker, company) gets the data. The public demo gives its own one, for its made-up companies.
    """
    budget = Budget(make_llm)
    data = (collect or collect_data)(ticker, company)
    if on_data:
        on_data(data)
    results = run_team(company, data, budget, on_done)
    warnings, signals = find_warnings(data, results), find_signals(data)
    manager = run_manager_agent(company, data, results, warnings, signals, budget.llm(NAME))
    if on_done:
        on_done(manager)
    return make_report(ticker, company, data, results, warnings, signals, manager, budget)


def make_report(ticker, company, data, results, warnings, signals, manager, budget):
    """Put all parts together. The comparison, warnings and disclaimer come from Python, not from the LLM."""
    return {
        "ticker": ticker,
        "company": company,
        "manager": manager,
        "comparison": describe_signals(signals),
        "agents": results,
        "warnings": warnings,
        "data": {name: item["data"] for name, item in data.items()},  # the calculated numbers behind the texts
        "sources": {name: {key: item[key] for key in ("source", "fetched_at")} for name, item in data.items()},
        "headlines": data["news"]["data"]["headlines"] if data["news"]["ok"] else [],
        "llm_calls": dict(budget.calls),  # real requests per agent
        "tokens": budget.tokens,
        "disclaimer": DISCLAIMER,
    }
