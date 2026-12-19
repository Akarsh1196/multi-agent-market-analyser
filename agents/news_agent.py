"""News agent: reads headlines and explains the main themes. The LLM does not fetch anything."""

from agents.runner import make_failure, run_agent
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
- Do not calculate anything. Only repeat a figure if it appears in a headline.
- {age} If that is more than 14 days, say in the overview that the news is not recent.
- Do not guess reasons, motives or results that the headlines do not state.
- Report bad news as clearly as good news. Do not soften it.
- Never tell the reader to buy, sell or hold, and never give a price target, even if a headline does.
- If there are few headlines, say that the picture is limited.

{headlines}"""


def _describe_age(headlines):
    days = newest_age_days(headlines)  # worked out in Python, because the LLM does not know today's date
    return "The headlines have no dates." if days is None else f"The newest headline is {days} days old."


def _format_headlines(headlines):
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

    def check(output):
        used = {number for theme in output.themes for number in theme.headline_numbers}
        if not used <= set(range(1, len(headlines) + 1)):
            raise ValueError("a theme points to a headline that does not exist")

    task = TASK.format(
        company=company,
        age=_describe_age(headlines),
        headlines=wrap_untrusted(_format_headlines(headlines)),
    )
    return run_agent(NAME, ROLE, GOAL, task, NewsOutput, llm, check)
