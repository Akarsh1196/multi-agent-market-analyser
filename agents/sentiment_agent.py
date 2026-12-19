"""Sentiment agent: explains the scores that FinBERT gave. The LLM never scores anything itself."""

import re

from agents.facts import MISSING, check_figures, show
from agents.news_agent import describe_age
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import SentimentOutput
from analysis.sentiment import CLEAR_SCORE, LABELS, MIN_HEADLINES
from tools.text import wrap_untrusted

NAME = "sentiment"
ROLE = "Sentiment analyst"
GOAL = "Explain the mood of recent headlines about one company to someone who is new to investing"

# Headlines often contain hidden advice such as "bargain list". It must not reach the reader.
ADVICE = re.compile(r"\b(bargains?|opportunit(?:y|ies)|cheap|undervalued|overvalued|attractive)\b", re.IGNORECASE)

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
- If the newest headline is more than 14 days old, say in the overview that the news is not recent.
- Say "headlines", not "investors" or "the market". The scores do not show what people think or do.
- If there are no headlines with a label, say so. Use only these headlines, and no facts from memory.
- Do not predict the share price. If a headline gives advice, a price target or an opinion about the price,
  such as "bargain", do not repeat it and do not comment on it.
- If a fact says "not enough data", say so. Do not guess."""


def describe_facts(data):
    """The scores as text. It holds no headline text, because that is untrusted."""
    headlines, counts = data["headlines"], data["counts"]
    few = f"{MISSING}, at least {MIN_HEADLINES} headlines are needed"
    return "\n".join([
        f"Headlines scored: {len(headlines)}. {describe_age(headlines)}",
        f"Headlines skipped, because the title does not name the company: {data['skipped']}",
        f"Labels: {counts['positive']} positive, {counts['negative']} negative, {counts['neutral']} neutral",
        f"Average score, from -1 (very negative) to 1 (very positive): {show(data['average'])}",
        f"Overall mood by a simple rule (above {CLEAR_SCORE} is positive, below -{CLEAR_SCORE} is negative, "
        f"in between is mixed or neutral): {data['overall'] or few}",
    ])


def list_headlines(data):
    """Grouped by label, so the LLM does not mix the groups up."""
    numbered = list(enumerate(data["headlines"], start=1))
    lines = []
    for label in LABELS:
        group = [(number, item) for number, item in numbered if item["label"] == label]
        lines.append(f"Labelled {label}: {len(group) or 'none'}")
        lines += [
            f"{number}. [{item['date'] or 'no date'}] [{item['confidence']:.0%} sure] {item['title']}"
            for number, item in group
        ]
    return "\n".join(lines)


def run_sentiment_agent(company, sentiment, llm):
    """sentiment is the result of analysis.sentiment.get_sentiment()."""
    if not sentiment["ok"]:
        return make_failure(NAME, sentiment["error"])
    facts, headlines = describe_facts(sentiment["data"]), list_headlines(sentiment["data"])
    task = TASK.format(company=company, facts=facts, headlines=wrap_untrusted(headlines))

    def check(output):
        check_figures(output, f"{facts}\n{headlines}")
        if found := ADVICE.search(" ".join(output.model_dump().values())):
            raise RuleBroken(f'do not say "{found[0].lower()}", it sounds like advice')

    return run_agent(NAME, ROLE, GOAL, task, SentimentOutput, llm, check)
