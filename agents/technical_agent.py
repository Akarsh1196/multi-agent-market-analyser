"""Technical agent: explains numbers that analysis/technical.py already calculated."""

from agents.facts import MISSING, check_figures, compare, show
from agents.runner import make_failure, run_agent
from agents.schemas import TechnicalOutput

NAME = "technical"
ROLE = "Technical analyst"
GOAL = "Explain what price patterns show, to someone who is new to charts"

TASK = """Explain these facts about the share price of {company}:

{facts}

Write four short parts of 1 to 3 sentences each:
- overview: what the trend and the RSI say together, in words. Do not just repeat the price
- trend: the trend and the two averages
- momentum: the RSI
- levels: support and resistance

Rules:
- These facts describe the past. Do not predict what the price will do next.
- Here, support and resistance are only the lowest and highest price in 60 trading days. Do not say why
  buyers or sellers acted.
- Keep each percentage in the direction given. "A is 10% above B" does not mean "B is 10% below A".
- If a fact says "not enough data", say so. Do not guess."""


def describe_facts(facts):
    """Turn the numbers into text for the LLM."""
    currency = f" {facts['currency']}" if facts["currency"] else ""
    return "\n".join([
        f"Last closing price: {show(facts['close'], currency)} on {facts['last_date']}",
        f"Trend by a simple rule (price, 50-day and 200-day average in order): {facts['trend'] or MISSING}",
        f"50-day average: {show(facts['average_50'], currency)}. Price compared with it: {compare(facts['percent_from_average_50'])}",
        f"200-day average: {show(facts['average_200'], currency)}. Price compared with it: {compare(facts['percent_from_average_200'])}",
        f"RSI over 14 days (scale 0 to 100, 70 or more is overbought, 30 or less is oversold): {show(facts['rsi'])}, {facts['rsi_zone'] or MISSING}",
        f"Support, the lowest price in 60 trading days: {show(facts['support'], currency)}. This level compared with the price: {compare(facts['support_percent_from_close'])}",
        f"Resistance, the highest price in 60 trading days: {show(facts['resistance'], currency)}. This level compared with the price: {compare(facts['resistance_percent_from_close'])}",
    ])


def run_technical_agent(company, technical, llm):
    """technical is the result of analysis.technical.get_technical()."""
    if not technical["ok"]:
        return make_failure(NAME, technical["error"])
    facts = describe_facts(technical["data"])

    task = TASK.format(company=company, facts=facts)
    return run_agent(
        NAME, ROLE, GOAL, task, TechnicalOutput, llm, check=lambda output: check_figures(output, facts, company)
    )
