"""Run only the Technical agent.

Run:  .venv/bin/python -m scripts.run_technical TCS.NS
"""

from agents.technical_agent import describe_facts, run_technical_agent
from analysis.technical import get_technical
from scripts.common import explain, start, stop_if_failed
from tools.prices import get_prices


def main():
    llm, ticker, company = start()
    technical = get_technical(get_prices(ticker))
    stop_if_failed(technical)
    facts = describe_facts(technical["data"])
    explain(f"Technical view of {company}", technical, facts, lambda: run_technical_agent(company, technical, llm))


if __name__ == "__main__":
    main()
