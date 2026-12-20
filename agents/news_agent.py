"""News agent: reads headlines and explains the main themes. The LLM does not fetch anything."""

from agents.facts import ADVICE, check_figures, check_opinions
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import NewsOutput
from tools.news import newest_age_days
from tools.text import wrap_untrusted

NAME = "news"
ROLE = "News analyst"
GOAL = "Explain what recent headlines say about one company, in simple English"

TASK = """Below are numbered headlines about {company}.

Find 1 to 5 themes. For each theme write a short title, explain it in 1 to 3 sentences, and list the
numbers of the headlines that support it. Also write an overview of 2 to 3 sentences.

Rules:
- Use only the headlines below. Do not add facts from memory.
- {age} If that is more than 14 days, say in the overview that the news is not recent.
- Do not guess reasons, motives or results that the headlines do not state.
- If there are few headlines, say that the picture is limited.
- If a headline gives advice or a price target, do not repeat it.

{headlines}

More rules:"""


def describe_age(headlines):
    days = newest_age_days(headlines)  # worked out in Python, because the LLM does not know today's date
    if days is None:
        return "The headlines have no dates."
    if days == 0:
        return "The newest headline is from today."
    return f"The newest headline is {days} day{'' if days == 1 else 's'} old."


def format_headlines(headlines):
    lines = []
    for number, item in enumerate(headlines, start=1):
        line = f"{number}. [{item['date'] or 'no date'}] {item['title']}"
        lines.append(f"{line} - {item['summary']}" if item["summary"] else line)
    return "\n".join(lines)


def run_news_agent(company, news, llm):
    """news is the result of tools.news.get_news(). Without news, the LLM is not called at all."""
    if not news["ok"]:
        return make_failure(NAME, news["error"])
    headlines = news["data"]["headlines"]
    age, text = describe_age(headlines), format_headlines(headlines)

    def check(output):
        used = {number for theme in output.themes for number in theme.headline_numbers}
        if not used <= set(range(1, len(headlines) + 1)):
            raise RuleBroken("a theme points to a headline that does not exist")
        check_figures(output, f"{age}\n{text}", company)
        check_opinions(output, ADVICE)

    task = TASK.format(
        company=company,
        age=age,
        headlines=wrap_untrusted(text),
    )
    return run_agent(NAME, ROLE, GOAL, task, NewsOutput, llm, check)
