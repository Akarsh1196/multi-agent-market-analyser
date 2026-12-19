"""Shared start and finish for the scripts that run one agent."""

import sys

from agents.llm import MissingKey, get_llm
from tools.ticker import validate_ticker


def start():
    """Return (llm, ticker, company name), or stop with a clear message."""
    try:
        llm = get_llm()
    except MissingKey as error:
        sys.exit(f"[SETUP NEEDED] {error}")
    profile = validate_ticker(sys.argv[1] if len(sys.argv) > 1 else "TCS.NS")
    if not profile["ok"]:
        sys.exit(f"[FAILED] {profile['error']}")
    return llm, profile["data"]["ticker"], profile["data"]["name"]


def stop_if_failed(answer):
    if not answer["ok"]:
        sys.exit(f"[FAILED] {answer['error']}")


def print_footer(data, answer):
    print(f"\nData: {data['source']}, fetched {data['fetched_at']}")
    print(f"Written by: {answer['model']} (LLM), {answer['llm_calls']} call(s)")
    print("For research and learning only. Not financial advice.")


def explain(title, result, facts, run):
    """Print the calculated facts, then the LLM's explanation. run() calls the agent."""
    print(f"{title}\n\nWorked out before the LLM:\n{facts}")
    answer = run()
    stop_if_failed(answer)
    print("\nExplained by the LLM:")
    for part, text in answer["output"].items():
        print(f"\n* {part.capitalize()}\n  {text}")
    print_footer(result, answer)
