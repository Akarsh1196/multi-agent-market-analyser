"""Run only the News agent.

Run:  .venv/bin/python -m scripts.run_news TCS.NS
"""

import sys

from agents.llm import MissingKey, get_llm
from agents.news_agent import run_news_agent
from tools.news import get_news, newest_age_days
from tools.ticker import validate_ticker


def main():
    try:
        llm = get_llm()
    except MissingKey as error:
        print(f"[SETUP NEEDED] {error}")
        return 1

    profile = validate_ticker(sys.argv[1] if len(sys.argv) > 1 else "TCS.NS")
    if not profile["ok"]:
        print(f"[FAILED] {profile['error']}")
        return 1
    company = profile["data"]["name"]
    news = get_news(profile["data"]["ticker"], company)
    answer = run_news_agent(company, news, llm)
    if not answer["ok"]:
        print(f"[FAILED] {answer['error']}")
        return 1

    headlines = news["data"]["headlines"]
    print(f"News about {company}\n\n{answer['output']['overview']}")
    for theme in answer["output"]["themes"]:
        print(f"\n* {theme['title']}\n  {theme['explanation']}")
        for number in theme["headline_numbers"]:
            print(f"    [{number}] {headlines[number - 1]['date']}  {headlines[number - 1]['title']}")
    days = newest_age_days(headlines)
    print(f"\nHeadlines: {news['source']}, fetched {news['fetched_at']}")
    print("Newest headline: " + ("no date" if days is None else f"{days} days old"))
    print(f"Written by: {answer['model']} (LLM), {answer['llm_calls']} call(s)")
    print("For research and learning only. Not financial advice.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
