"""Run only the Fundamentals agent.

Run:  .venv/bin/python -m scripts.run_fundamentals TCS.NS
"""

from agents.fundamentals_agent import describe_facts, run_fundamentals_agent
from analysis.fundamentals import get_analysis
from scripts.common import explain, start, stop_if_failed
from tools.fundamentals import get_fundamentals


def main():
    llm, ticker, company = start()
    analysis = get_analysis(get_fundamentals(ticker))
    stop_if_failed(analysis)
    facts = describe_facts(analysis["data"])
    explain(f"Company numbers of {company}", analysis, facts, lambda: run_fundamentals_agent(company, analysis, llm))


if __name__ == "__main__":
    main()
