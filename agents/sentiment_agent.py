"""Sentiment agent: explains the scores that FinBERT gave. The LLM never scores anything itself."""

import re

from agents.facts import MISSING, check_figures, check_opinions, show
from agents.news_agent import describe_age
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import SentimentOutput
from analysis.sentiment import CLEAR_SCORE, LABELS, MIN_HEADLINES
from tools.text import wrap_untrusted

NAME = "sentiment"
ROLE = "Sentiment analyst"
GOAL = "Explain the mood of recent headlines about one company to someone who is new to investing"

TASK = """FinBERT, an AI model, judged the wording of recent headlines about {company}.

{facts}

{headlines}

First fill in "subjects": for every headline labelled positive or negative, the name of the company that the good or
bad news is about. A label judges only the wording, so this can be another company than {company}. For example,
"A overtakes B. Is the champion in trouble?" labelled negative is bad news about B, not about A.

Then write four short parts of 1 to 3 sentences each:
- overview: the overall mood, how clear it is, and how old the news is
- positive: what the headlines labelled positive are about
- negative: what the headlines labelled negative are about
- doubts: headlines whose label does not seem to fit their words, with their numbers. Include headlines
  labelled positive or neutral that also hold bad news, and say what it is. If all fit, say so

Rules:
- The labels and scores are final. In "doubts" you may question a label, but never give a new score.
- If the news in a headline is about another company, name that company in "positive" or "negative" and say that the
  news is about it. Never report it as news about {company}.
- Use the overall mood exactly as given above.
- If the newest headline is more than 14 days old, say in the overview that the news is not recent.
- Say "headlines", not "investors" or "the market". The scores do not show what people think or do.
{mixed_rule}- If there are no headlines with a label, say so. Use only these headlines, and no facts from memory.
- Do not predict the share price. If a headline gives advice, a price target or an opinion about the price,
  such as "bargain", do not repeat it and do not comment on it.
- If a fact says "not enough data", say so. Do not guess."""

INSIDE = "Negative parts inside headlines with another label"
# Only used when such parts were found. Told "none", the LLM wrote that there was no bad news, but we miss some.
MIXED_RULE = f"""- Name every item under "{INSIDE}" in "negative" too, and say in the overview
  that some headlines mix good and bad news. Do not write that there is no negative news.
"""


def count_bad_parts(data):
    return sum(len(item["bad_parts"]) for item in data["headlines"])


def describe_facts(data):
    """The scores as text. It holds no headline text, because that is untrusted."""
    headlines, counts = data["headlines"], data["counts"]
    few = f"{MISSING}, at least {MIN_HEADLINES} headlines are needed"
    inside = count_bad_parts(data)
    return "\n".join([
        f"Headlines scored: {len(headlines)}. {describe_age(headlines)}",
        f"Headlines skipped, because the title does not name the company: {data['skipped']}",
        f"Labels: {counts['positive']} positive, {counts['negative']} negative, {counts['neutral']} neutral",
        *([f"{INSIDE}: {inside}"] if inside else []),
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
    inside = [f'From headline {number}: "{part}"' for number, item in numbered for part in item["bad_parts"]]
    if inside:
        lines += [f"{INSIDE}: {len(inside)}", *inside]
    return "\n".join(lines)


def _stems(text):
    """The first 4 letters of longer words, so "growing" also matches "growth"."""
    return {word[:4] for word in re.findall(r"[a-z]{4,}", text.lower())}


def check_bad_parts(output, data, company):
    """Reject an answer whose "negative" part shares no word with a bad piece. This is a simple word match."""
    said = _stems(output.negative)
    for number, item in enumerate(data["headlines"], start=1):
        for part in item["bad_parts"]:
            words = _stems(part) - _stems(company)
            if words and not words & said:
                # Only the number is repeated, so this cannot carry injected text.
                raise RuleBroken(f'"negative" must name the negative part inside headline {number}')


def check_subjects(output, data, company):
    """Reject an answer that does not name the other company when a label is about that one.

    The LLM itself says who each headline is about, so this only finds answers that contradict themselves.
    """
    subjects = {subject.headline_number: subject.company for subject in output.subjects}
    for number, item in enumerate(data["headlines"], start=1):
        label = item["label"]
        if label == "neutral":
            continue
        if number not in subjects:
            raise RuleBroken(f'"subjects" must contain headline {number}')
        name = _stems(subjects[number])
        if name and not name & _stems(company) and not name & _stems(getattr(output, label)):
            # Only the number and label are repeated, so this cannot carry injected text.
            raise RuleBroken(f'the news in headline {number} is about another company, name that company in "{label}"')


def run_sentiment_agent(company, sentiment, llm):
    """sentiment is the result of analysis.sentiment.get_sentiment()."""
    if not sentiment["ok"]:
        return make_failure(NAME, sentiment["error"])
    facts, headlines = describe_facts(sentiment["data"]), list_headlines(sentiment["data"])
    mixed_rule = MIXED_RULE if count_bad_parts(sentiment["data"]) else ""
    task = TASK.format(company=company, facts=facts, headlines=wrap_untrusted(headlines), mixed_rule=mixed_rule)

    def check(output):
        check_figures(output, f"{facts}\n{headlines}", company)
        check_opinions(output)  # headlines often contain hidden advice, such as "bargain list"
        check_bad_parts(output, sentiment["data"], company)
        check_subjects(output, sentiment["data"], company)

    return run_agent(NAME, ROLE, GOAL, task, SentimentOutput, llm, check)
