"""Run only the News agent.

Run:  .venv/bin/python -m scripts.run_news TCS.NS
"""

from agents.news_agent import run_news_agent
from scripts.common import print_footer, start, stop_if_failed
from tools.news import get_news, newest_age_days


def main():
    llm, ticker, company = start()
    news = get_news(ticker, company)
    answer = run_news_agent(company, news, llm)
    stop_if_failed(answer)

    headlines = news["data"]["headlines"]
    print(f"News about {company}\n\n{answer['output']['overview']}")
    for theme in answer["output"]["themes"]:
        print(f"\n* {theme['title']}\n  {theme['explanation']}")
        for number in theme["headline_numbers"]:
            print(f"    [{number}] {headlines[number - 1]['date']}  {headlines[number - 1]['title']}")
    days = newest_age_days(headlines)
    print("\nNewest headline: " + ("no date" if days is None else f"{days} days old"))
    print_footer(news, answer)


if __name__ == "__main__":
    main()
