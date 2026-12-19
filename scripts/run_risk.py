"""Run only the Risk agent.

Run:  .venv/bin/python -m scripts.run_risk TCS.NS
"""

from agents.risk_agent import describe_facts, run_risk_agent
from analysis.risk import find_market, get_risk
from scripts.common import explain, start, stop_if_failed
from tools.prices import get_prices


def main():
    llm, ticker, company = start()
    market_ticker, market_name = find_market(ticker) or (None, None)
    market = get_prices(market_ticker) if market_ticker else None
    risk = get_risk(get_prices(ticker), market, market_name)
    stop_if_failed(risk)
    facts = describe_facts(risk["data"])
    explain(f"Risk view of {company}", risk, facts, lambda: run_risk_agent(company, risk, llm))


if __name__ == "__main__":
    main()
