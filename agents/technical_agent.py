"""Technical agent: explains numbers that analysis/technical.py already calculated."""

from agents.numbers import turned_around, unknown_numbers
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import TechnicalOutput

NAME = "technical"
ROLE = "Technical analyst"
GOAL = "Explain what price patterns show, to someone who is new to charts"

TASK = """Explain these facts about the share price of {company}:

{facts}

Write four short parts of 1 to 3 sentences each:
- overview: the main picture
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
    """Turn the numbers into text. "Above" and "below" are decided here, not by the LLM."""

    def show(value, unit=""):
        return "not enough data" if value is None else f"{value:,.2f}{unit}"

    def compare(value):
        return "not enough data" if value is None else f"{abs(value):.2f}% {'below' if value < 0 else 'above'}"

    currency = f" {facts['currency']}" if facts["currency"] else ""
    return "\n".join([
        f"Last closing price: {show(facts['close'], currency)} on {facts['last_date']}",
        f"Trend by a simple rule (price, 50-day and 200-day average in order): {facts['trend'] or 'not enough data'}",
        f"50-day average: {show(facts['average_50'], currency)}. Price compared with it: {compare(facts['percent_from_average_50'])}",
        f"200-day average: {show(facts['average_200'], currency)}. Price compared with it: {compare(facts['percent_from_average_200'])}",
        f"RSI over 14 days (scale 0 to 100, 70 or more is overbought, 30 or less is oversold): {show(facts['rsi'])}, {facts['rsi_zone'] or 'not enough data'}",
        f"Support, the lowest price in 60 trading days: {show(facts['support'], currency)}. This level compared with the price: {compare(facts['support_percent_from_close'])}",
        f"Resistance, the highest price in 60 trading days: {show(facts['resistance'], currency)}. This level compared with the price: {compare(facts['resistance_percent_from_close'])}",
    ])


def run_technical_agent(company, technical, llm):
    """technical is the result of analysis.technical.get_technical()."""
    if not technical["ok"]:
        return make_failure(NAME, technical["error"])
    facts = describe_facts(technical["data"])

    def check(output):
        text = " ".join(output.model_dump().values())
        if unknown_numbers(text, facts):
            raise RuleBroken("it contained a figure that is not in the facts")
        if turned_around(text, facts):
            raise RuleBroken("a percentage was turned around, keep above and below exactly as in the facts")

    return run_agent(NAME, ROLE, GOAL, TASK.format(company=company, facts=facts), TechnicalOutput, llm, check)
