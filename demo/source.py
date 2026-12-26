"""Reads the made-up companies from demo/data. The functions answer like the tools of the same name, without internet."""

import json
from pathlib import Path

from demo.companies import SOURCE
from tools.result import make_error
from tools.search import clean_search, has_all_words, refuse_search
from tools.ticker import TICKER_PATTERN

FOLDER = Path(__file__).resolve().parent / "data"
COMPANIES, MARKET, HISTORY = "companies", "market", "history"  # folder and file names
REPORTS = FOLDER / "reports"  # the saved debates are next to it, like those of the evaluation


def _read(name):
    """Read again each time, because the caller may change its answer."""
    return json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))


def tickers():
    return sorted(path.stem for path in (FOLDER / COMPANIES).glob("*.json"))


def _load(ticker, part):
    """Only names from tickers() are opened, so no other file can be reached."""
    if ticker not in tickers():
        return make_error("not enough data: this demo has only made-up companies", SOURCE)
    company = _read(f"{COMPANIES}/{ticker}")
    return {"data": company[part], "source": SOURCE, "fetched_at": company["made_at"], "ok": True, "error": None}


def validate_ticker(text):
    ticker = text.strip().upper()
    if not TICKER_PATTERN.fullmatch(ticker):
        return make_error("invalid ticker, search for a company of the demo", "input check")
    return _load(ticker, "profile")


def get_prices(ticker):
    return _load(ticker, "prices")


def get_fundamentals(ticker):
    return _load(ticker, "fundamentals")


def get_news(ticker):
    return _load(ticker, "news")


def get_market():
    market = _read(MARKET)
    return {"data": market["prices"], "source": SOURCE, "fetched_at": market["made_at"], "ok": True, "error": None}


def search_stocks(text):
    """The companies with the typed words. For anything else all of them, so nobody has to know the made-up names."""
    text = clean_search(text)
    if text is None:
        return refuse_search()
    profiles = [_load(ticker, "profile") for ticker in tickers()]
    stocks = [{name: profile["data"][name] for name in ("ticker", "name", "exchange")} for profile in profiles]
    fitting = [stock for stock in stocks if has_all_words(text, stock)]
    return {**profiles[0], "data": {"matches": fitting or stocks, "is_guess": not fitting}}


class SavedViews:
    """Stands in for api/memory.py: past views that were worked out once from the made-up data of those days."""

    def load(self, ticker):
        return _read(HISTORY).get(ticker, {"views": [], "changes": []})
