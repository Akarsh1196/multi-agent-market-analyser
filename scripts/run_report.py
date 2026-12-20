"""Run all agents and print one full report.

Run:  .venv/bin/python -m scripts.run_report TCS.NS
Add --graph to use the LangGraph version. The report has the same parts.
"""

import sys
import time

from agents import graph, manager_agent
from agents.llm import get_llm
from scripts.common import start


def show_progress(result):
    state = "done" if result["ok"] else f"FAILED: {result['error']}"
    print(f"  {result['agent']:13}{state}", flush=True)


def print_agent(name, result, headlines):
    print(f"\n--- {name.upper()} ---")
    if not result["ok"]:
        print(f"Could not run: {result['error']}")
        return
    for part, value in result["output"].items():
        if isinstance(value, str):
            print(f"{part.capitalize()}: {value}")
            continue
        for theme in value:  # only the News agent has a list
            print(f"* {theme['title']}: {theme['explanation']}")
            for number in theme["headline_numbers"]:
                print(f"    [{headlines[number - 1]['date']}] {headlines[number - 1]['title']}")


def print_report(report):
    manager = report["manager"]
    print(f"\n===== REPORT: {report['company']} ({report['ticker']}) =====")
    if manager["ok"]:
        for part, text in manager["output"].items():
            print(f"\n{part.upper()}\n{text}")
    else:
        print(f"\nNo summary: {manager['error']}")
    print("\nCOMPARISON (simple rules in Python)")
    for line in report["comparison"]:
        print(f"* {line}")
    print("\nWEAK POINTS OF THIS REPORT")
    for warning in report["warnings"] or ["none found"]:
        print(f"* {warning}")
    for name, result in report["agents"].items():
        print_agent(name, result, report["headlines"])
    print("\nSOURCES")
    for name, item in report["sources"].items():
        print(f"* {name}: {item['source']}, fetched {item['fetched_at']}")
    print(f"\n{report['disclaimer']}")


def main():
    build_report = manager_agent.build_report
    if "--graph" in sys.argv:
        sys.argv.remove("--graph")
        build_report = graph.build_report
    _, ticker, company = start()
    began = time.monotonic()
    print(f"Working on {company}:")
    report = build_report(ticker, company, get_llm, show_progress)
    print_report(report)
    calls = report["llm_calls"]
    more = ", ".join(f"{name} {count}" for name, count in calls.items() if count > 1)
    print(f"{sum(calls.values())} LLM calls{f' (more than one: {more})' if more else ''}, "
          f"{report['tokens']:,} tokens, {time.monotonic() - began:.0f} seconds")


if __name__ == "__main__":
    main()
