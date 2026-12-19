"""Run all agents and print one full report.

Run:  .venv/bin/python -m scripts.run_report TCS.NS
"""

import time

from agents.llm import get_llm
from agents.manager_agent import build_report
from scripts.common import start


def show_progress(result):
    state = "done" if result["ok"] else f"FAILED: {result['error']}"
    print(f"  {result['agent']:13}{state}", flush=True)


def print_points(title, points):
    print(f"\n{title}")
    for point in points or []:
        print(f"* {point['text']}")
        for fact in point["facts"]:
            print(f"    [{fact['agent']}] {fact['text']}")
    if not points:
        print("* none found")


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
        print(f"\n{manager['output']['overview']}")
        print_points("WHERE THE AGENTS AGREE", manager["output"]["agreements"])
        print_points("WHERE THEY DISAGREE", manager["output"]["disagreements"])
    else:
        print(f"\nNo summary: {manager['error']}")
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
    _, ticker, company = start()
    began = time.monotonic()
    print(f"Working on {company}:")
    report = build_report(ticker, company, get_llm, show_progress)
    print_report(report)
    print(f"{report['llm_calls']} LLM calls, {time.monotonic() - began:.0f} seconds")


if __name__ == "__main__":
    main()
