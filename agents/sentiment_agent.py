"""Sentiment agent: explains the scores that FinBERT gave. The LLM never scores anything itself."""

from agents.facts import MISSING, check_figures, show
from agents.news_agent import describe_age
from agents.runner import make_failure, run_agent
from agents.schemas import SentimentOutput
from analysis.sentiment import CLEAR_SCORE, MIN_HEADLINES
from tools.text import wrap_untrusted

NAME = "sentiment"
ROLE = "Sentiment analyst"
GOAL = "Explain the mood of recent headlines about one company to someone who is new to investing"

TASK = """FinBERT, an AI model, judged the wording of recent headlines about {company}.

{facts}

{headlines}

Write four short parts of 1 to 3 sentences each:
- overview: the overall mood, how clear it is, and how old the news is
- positive: what the headlines labelled positive are about
- negative: what the headlines labelled negative are about
- doubts: headlines whose label does not seem to fit their words, with their numbers. If all fit, say so

Rules:
- The labels and scores are final. In "doubts" you may question a label, but never give a new score.
- Use the overall mood exactly as given above.
- Say "headlines", not "investors" or "the market". The scores do not show what people think or do.
- If there are no headlines with a label, say so. Use only these headlines, and no facts from memory.
- Do not predict the share price. If a headline gives advice or a price target, do not repeat it.
- If a fact says "not enough data", say so. Do not guess."""


def describe_facts(data):
    """The scores as text. It holds no headline text, because that is untrusted."""
    headlines, counts = data["headlines"], data["counts"]
    few = f"{MISSING}, at least {MIN_HEADLINES} headlines are needed"
    return "\n".join([
        f"Headlines scored: {len(headlines)}. {describe_age(headlines)}",
        f"Labels: {counts['positive']} positive, {counts['negative']} negative, {counts['neutral']} neutral",
        f"Average score, from -1 (very negative) to 1 (very positive): {show(data['average'])}",
        f"Overall mood by a simple rule (above {CLEAR_SCORE} is positive, below -{CLEAR_SCORE} is negative, "
        f"in between is mixed or neutral): {data['overall'] or few}",
    ])


def list_headlines(data):
    return "\n".join(
        f"{number}. [{item['date'] or 'no date'}] [{item['label']}, {item['confidence']:.0%} sure] {item['title']}"
        for number, item in enumerate(data["headlines"], start=1)
    )


def run_sentiment_agent(company, sentiment, llm):
    """sentiment is the result of analysis.sentiment.get_sentiment()."""
    if not sentiment["ok"]:
        return make_failure(NAME, sentiment["error"])
    facts, headlines = describe_facts(sentiment["data"]), list_headlines(sentiment["data"])
    task = TASK.format(company=company, facts=facts, headlines=wrap_untrusted(headlines))
    return run_agent(
        NAME, ROLE, GOAL, task, SentimentOutput, llm,
        check=lambda output: check_figures(output, f"{facts}\n{headlines}"),
    )
