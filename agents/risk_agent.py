"""Risk agent: explains numbers that analysis/risk.py already calculated."""

from agents.facts import MISSING, check_figures, compare, show
from agents.runner import make_failure, run_agent
from agents.schemas import RiskOutput

NAME = "risk"
ROLE = "Risk analyst"
GOAL = "Explain how bumpy a share price has been, to someone who is new to investing"

TASK = """Explain these facts about the share price of {company}:

{facts}

Write four short parts of 1 to 3 sentences each:
- overview: what the numbers say together, in words. Do not just repeat them
- volatility: how much the price jumps around, compared with the market if that is given
- drawdown: the biggest fall, compared with the market if that is given, and where the price is now compared with the peak
- beta: how much the stock moved when the market moved (beta), and how reliable that link was (correlation)

Rules:
- These facts describe the past. Do not predict future moves or losses.
- Do not call the stock safe, or suitable for anyone.
- The two max drawdowns can be on different dates. Do not say they happened at the same time.
- The overview must agree with the "Overall bumpiness" fact.
- If a fact says "not enough data", say so. Do not guess."""


def describe_facts(facts):
    """Turn the numbers into text for the LLM."""
    market = facts["market_name"] or "the market index"
    fall = facts["max_drawdown"]
    if fall == 0:
        drawdown = "none, the closing price never fell below an earlier close"
    else:
        drawdown = f"{abs(fall):.2f}%, from the close on {facts['peak_date']} to the close on {facts['low_date']}"
    market_fall = facts["market_max_drawdown"]
    bumpier = MISSING
    if facts["market_volatility"] is not None:
        is_more = facts["volatility"] > facts["market_volatility"]
        bumpier = f"the stock was {'more' if is_more else 'not more'} volatile than {market}"
    beta = MISSING
    if facts["beta"] is not None:
        side = "opposite" if facts["beta"] < 0 else "same"
        extra = facts["beta_percent_from_market"]
        beta = (
            f"{show(facts['beta'])}. Beta tells how much the stock moved for each move of the market. On average, when {market} moved 1%, the stock moved "
            f"{show(abs(facts['beta']))}% in the {side} direction. "
            f"This market-linked part is {abs(extra):.0f}% {'smaller' if extra < 0 else 'larger'} than the move of "
            f"{market} itself. Beta does not show how bumpy the stock was overall, volatility does"
        )
    return "\n".join([
        f"Period: {facts['first_date']} to {facts['last_date']}, daily closing prices",
        f"Volatility of the stock, as a yearly figure: {show(facts['volatility'], '%')}",
        f"Volatility of {market}, as a yearly figure: {show(facts['market_volatility'], '%')}",
        f"Overall bumpiness: {bumpier}",
        f"Max drawdown, the biggest fall from a peak: {drawdown}",
        f"Max drawdown of {market} over the whole period, on its own dates: {show(None if market_fall is None else abs(market_fall), '%')}",
        f"Latest close compared with the highest close of the period: {compare(facts['percent_from_peak'])}",
        f"Beta against {market}: {beta}",
        f"Correlation with {market}, how reliably the two moved together (1 is always together, 0 is no link, -1 is always opposite): {show(facts['correlation'])}",
    ])


def run_risk_agent(company, risk, llm):
    """risk is the result of analysis.risk.get_risk()."""
    if not risk["ok"]:
        return make_failure(NAME, risk["error"])
    facts = describe_facts(risk["data"])
    task = TASK.format(company=company, facts=facts)
    return run_agent(NAME, ROLE, GOAL, task, RiskOutput, llm, check=lambda output: check_figures(output, facts))
