"""Recent headlines about one company. All text here is UNTRUSTED, so it is cleaned first."""

import re
from datetime import date, datetime, timezone

from tools.cache import cached_fetch
from tools.result import NotEnoughData
from tools.text import clean_text
from tools.yahoo import SOURCE, yf

CACHE_SECONDS = 30 * 60
FETCH_COUNT = 30  # ask for more than we need, because many will be unrelated
KEEP_COUNT = 10
OLD_NEWS_DAYS = 14  # after this we call the news old

COMPANY_ENDINGS = {"limited", "ltd", "inc", "incorporated", "corporation", "corp", "company", "co", "plc"}


def _name_words(name):
    return [word for word in name.replace(",", " ").split() if word.lower().strip(".") not in COMPANY_ENDINGS]


def short_name(name):
    """The first two words of the name, such as "Tata Consultancy"."""
    return " ".join(_name_words(name)[:2])


def is_relevant(text, ticker, name):
    """True if the text mentions the company. This is a simple word match, not an AI model.

    It looks for the ticker symbol or the first two words of the name,
    for example "TCS" or "Tata Consultancy".
    """
    symbol = ticker.split(".")[0]
    short = short_name(name)

    if short and re.search(rf"(?<!\w){re.escape(short)}(?!\w)", text, re.IGNORECASE):
        return True
    if len(symbol) < 2:
        return False  # one-letter symbols like "F" would match almost anything
    # Short symbols must be in capitals, so "IT" does not match the word "it".
    flags = re.IGNORECASE if len(symbol) > 4 else 0
    return re.search(rf"(?<!\w){re.escape(symbol)}(?!\w)", text, flags) is not None


def title_names_company(title, ticker, name):
    """A looser check, for stories that already passed is_relevant(): the first word of the name is enough.

    Headlines often shorten names. "HDFC is lagging" is about HDFC Bank.
    """
    words = [word for word in _name_words(name) if word.lower() != "the"]
    first_word = bool(words) and re.search(rf"(?<!\w){re.escape(words[0])}(?!\w)", title) is not None
    return first_word or is_relevant(title, ticker, name)


def _read_date(value):
    """Keep only a real date like 2026-01-31. Anything else becomes None."""
    try:
        return date.fromisoformat(clean_text(value)[:10]).isoformat()
    except ValueError:
        return None


def days_since(day):
    return max(0, (datetime.now(timezone.utc).date() - date.fromisoformat(day)).days)


def newest_age_days(headlines):
    """How many days old the newest headline is, or None if no headline has a date."""
    dates = [item["date"] for item in headlines if item["date"]]
    return days_since(max(dates)) if dates else None


def read_item(item):
    content = item.get("content") or {}
    url = (content.get("canonicalUrl") or {}).get("url")
    return {
        "date": _read_date(content.get("pubDate")),
        "title": clean_text(content.get("title")),
        "summary": clean_text(content.get("summary"), max_length=500),
        "publisher": clean_text((content.get("provider") or {}).get("displayName")) or None,
        # Only normal web links: "javascript:" links could run code in the browser.
        "url": url if isinstance(url, str) and url.startswith("https://") else None,
    }


def _download_news(ticker, name):
    items = [read_item(item) for item in yf.Ticker(ticker).get_news(count=FETCH_COUNT)]
    items = [item for item in items if item["title"]]
    related = [item for item in items if is_relevant(f"{item['title']} {item['summary']}", ticker, name)]
    if not related:
        raise NotEnoughData(f"{len(items)} headlines found, but none mention this company")
    related.sort(key=lambda item: item["date"] or "", reverse=True)
    return {"headlines": related[:KEEP_COUNT], "found": len(items), "related": len(related)}


def get_news(ticker, name):
    """Return up to 10 headlines that mention the company, newest first."""
    return cached_fetch(f"news-{ticker}", CACHE_SECONDS, SOURCE, _download_news, ticker, name)
