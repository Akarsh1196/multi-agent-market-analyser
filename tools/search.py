"""Find a company by its name, so nobody has to know that Asian Paints is ASIANPAINT.NS.

Yahoo searches. Python only sorts, and helps with typing mistakes, which Yahoo does not understand. No AI.
"""

import re
from difflib import SequenceMatcher

from tools.cache import cached_fetch
from tools.result import NotEnoughData, make_error
from tools.text import clean_text
from tools.ticker import TICKER_PATTERN
from tools.yahoo import SOURCE, yf

CACHE_SECONDS = 24 * 60 * 60
MIN_LETTERS, MAX_LETTERS = 2, 40
MOST = 6  # suggestions
# Yahoo's codes. The order decides which listing of the same company comes first. Others, such as Frankfurt, are left out.
EXCHANGES = ["NSI", "BSE", "NMS", "NYQ", "NGM", "NCM", "ASE"]
GUESS_LETTERS = 5  # shorter texts are similar to too many names
CLOSE_ENOUGH = 0.75  # 1 is the same spelling. Chosen by trying about ten mistakes, not measured on a test set


def _ask_yahoo(text):
    quotes = yf.Search(text, max_results=20, news_count=0, lists_count=0, timeout=8).quotes
    stocks = [
        {"ticker": quote["symbol"], "exchange": quote["exchange"],
         "name": clean_text(quote.get("longname") or quote.get("shortname"), 80) or quote["symbol"]}
        for quote in quotes
        if quote.get("quoteType") == "EQUITY" and quote.get("exchange") in EXCHANGES
        and TICKER_PATTERN.fullmatch(quote.get("symbol", ""))
    ]
    return [stock for stock in stocks if "ETF" not in stock["name"].split()]  # Yahoo calls some Indian funds companies


def _squash(text):
    """Only letters and digits, so "Asian Paints" and "asianpaints" are the same."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _similarity(text, stock):
    """How alike the spelling is, from 0 to 1. The name is cut, because people leave out "Limited"."""
    typed = _squash(text)
    names = (_squash(stock["name"])[:len(typed)], _squash(stock["ticker"].split(".")[0]))
    return max(SequenceMatcher(None, typed, name).ratio() for name in names)


def _guess(text):
    """Yahoo found nothing that fits. Search for the parts that may be right and keep names with nearly the same spelling."""
    words = sorted(text.split(), key=len, reverse=True)
    longest = words[0]
    parts = (words[:3] if len(words) > 1 else []) + [longest[:-1], longest[:max(3, len(longest) // 2)]]
    for part in dict.fromkeys(part for part in parts if len(part) >= 3):
        close = [stock for stock in _ask_yahoo(part) if _similarity(text, stock) >= CLOSE_ENOUGH]
        if close:
            best = max(_similarity(text, stock) for stock in close)
            return [stock for stock in close if _similarity(text, stock) > best - 0.1]
    return []


def _sort(text, stocks):
    """The typed ticker first, then Yahoo's order, but all listings of one company together."""
    places = {}
    for stock in stocks:
        places.setdefault(_squash(stock["name"]), len(places))
    return sorted(stocks, key=lambda stock: (
        stock["ticker"].lower() != text, places[_squash(stock["name"])], EXCHANGES.index(stock["exchange"])))


def has_all_words(text, stock):
    """Yahoo sometimes answers with something else, such as MP Materials for "m&m"."""
    return all(_squash(word) in _squash(stock["name"]) + " " + stock["ticker"].lower() for word in text.split())


def _looks_right(text, stocks):
    return any(has_all_words(text, stock) or _similarity(text, stock) == 1 for stock in stocks)


def _find(text):
    found = _ask_yahoo(text) or _ask_yahoo(text)  # now and then its answer is empty for no reason
    guesses = _guess(text) if not _looks_right(text, found) and len(_squash(text)) >= GUESS_LETTERS else []
    if not guesses and not found:
        raise NotEnoughData("no company found")  # an error, so it is not saved for a day
    others = [stock for stock in found if stock not in guesses]
    return {"matches": _sort(text, guesses + others)[:MOST], "is_guess": not _looks_right(text, found + guesses)}


def clean_search(text):
    """The typed text in small letters and without strange signs, or None if nothing can be searched with it."""
    text = " ".join(re.sub(r"[^\w&.-]", " ", text.lower()).split()) if isinstance(text, str) else ""
    return text if MIN_LETTERS <= len(text) <= MAX_LETTERS and _squash(text) else None


def refuse_search():
    return make_error(f"invalid search, type {MIN_LETTERS} to {MAX_LETTERS} letters of a company name", "input check")


def search_stocks(text):
    """Up to six stocks for a name or a part of it. is_guess is True if none of them has the typed words."""
    text = clean_search(text)
    if text is None:
        return refuse_search()
    return cached_fetch(f"search-{text}", CACHE_SECONDS, SOURCE, _find, text)
