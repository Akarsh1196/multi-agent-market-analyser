"""Check what the user typed before any agent runs."""

import re

from tools.cache import cached_fetch
from tools.result import NotEnoughData, make_error
from tools.text import clean_text
from tools.yahoo import SOURCE, yf

CACHE_SECONDS = 24 * 60 * 60

# Letters, digits, "&" and "-", then an optional market ending. Examples: AAPL, TCS.NS, M&M.NS
TICKER_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9&-]{0,19}(\.[A-Z]{1,3})?")


def _download_profile(ticker):
    try:
        info = yf.Ticker(ticker).info
    except Exception as error:
        # 404 means Yahoo answered "I do not know this ticker", so do not retry.
        if getattr(getattr(error, "response", None), "status_code", None) == 404:
            raise NotEnoughData("ticker not found") from error
        raise
    if info.get("quoteType") != "EQUITY":
        raise NotEnoughData("this is not a company stock")
    return {
        "ticker": ticker,
        "name": clean_text(info.get("longName") or info.get("shortName")) or ticker,
        "exchange": clean_text(info.get("exchange")) or None,
        "currency": clean_text(info.get("currency")) or None,
    }


def validate_ticker(text):
    """Check the format, then ask Yahoo whether the stock exists."""
    ticker = text.strip().upper() if isinstance(text, str) else ""
    if not TICKER_PATTERN.fullmatch(ticker):
        # We do not repeat the input in the message, because it is untrusted text.
        return make_error("invalid ticker, try something like TCS.NS or AAPL", "input check")
    return cached_fetch(f"profile-{ticker}", CACHE_SECONDS, SOURCE, _download_profile, ticker)
