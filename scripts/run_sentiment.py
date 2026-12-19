"""Run only the Sentiment agent.

Run:  .venv/bin/python -m scripts.run_sentiment TCS.NS
"""

from agents.sentiment_agent import describe_facts, list_headlines, run_sentiment_agent
from analysis.sentiment import get_sentiment
from scripts.common import explain, start, stop_if_failed
from tools.news import get_news


def main():
    llm, ticker, company = start()
    sentiment = get_sentiment(get_news(ticker, company), ticker, company)
    stop_if_failed(sentiment)
    data = sentiment["data"]
    facts = f"{describe_facts(data)}\n\nLabels by FinBERT (an AI model on this computer, it can be wrong):\n{list_headlines(data)}"
    explain(f"Mood of the headlines about {company}", sentiment, facts, lambda: run_sentiment_agent(company, sentiment, llm))


if __name__ == "__main__":
    main()
