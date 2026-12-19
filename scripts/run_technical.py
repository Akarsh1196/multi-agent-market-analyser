"""Run only the Technical agent.

Run:  .venv/bin/python -m scripts.run_technical TCS.NS
"""

from agents.technical_agent import describe_facts, run_technical_agent
from analysis.technical import get_technical
from scripts.common import print_footer, start, stop_if_failed
from tools.prices import get_prices


def main():
    llm, ticker, company = start()
    technical = get_technical(get_prices(ticker))
    stop_if_failed(technical)
    print(f"Technical view of {company}\n\nCalculated in Python:\n{describe_facts(technical['data'])}")

    answer = run_technical_agent(company, technical, llm)
    stop_if_failed(answer)
    print("\nExplained by the LLM:")
    for part, text in answer["output"].items():
        print(f"\n* {part.capitalize()}\n  {text}")
    print_footer(technical, answer)


if __name__ == "__main__":
    main()
