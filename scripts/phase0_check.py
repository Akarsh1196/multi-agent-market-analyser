"""Phase 0 check: can we fetch real prices and news for one stock?

Run:  .venv/bin/python scripts/phase0_check.py
"""

import html
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone

import yfinance as yf

TICKER = "TCS.NS"
DAYS = 30
HEADLINE_COUNT = 5
MAX_TITLE_LENGTH = 200


def clean_text(text):
    """Make untrusted text from the internet safe to print: no HTML, no hidden characters."""
    text = html.unescape(text)  # "&lt;b&gt;" becomes "<b>", so the next line can remove it
    text = re.sub(r"<[^>]*>", " ", text)
    # Unicode categories starting with "C" are control and invisible characters.
    text = "".join(" " if unicodedata.category(ch).startswith("C") else ch for ch in text)
    return " ".join(text.split())[:MAX_TITLE_LENGTH]


def parse_headlines(items, limit=HEADLINE_COUNT):
    """Keep only the fields we need from Yahoo's news items. Skip items with no title."""
    headlines = []
    for item in items:
        content = item.get("content") or {}
        title = clean_text(content.get("title") or "")
        if title:
            headlines.append({"date": (content.get("pubDate") or "unknown")[:10], "title": title})
    return headlines[:limit]


def fetch_prices(ticker, days=DAYS):
    """Return a table of daily prices for the last `days` calendar days."""
    start = (datetime.now(timezone.utc) - timedelta(days=days)).date()
    prices = yf.Ticker(ticker).history(start=start, timeout=10)
    if prices.empty:
        raise ValueError(f"no prices returned for {ticker}")
    return prices[["Open", "High", "Low", "Close", "Volume"]]


def fetch_headlines(ticker):
    """Return the latest cleaned headlines."""
    headlines = parse_headlines(yf.Ticker(ticker).news)
    if not headlines:
        raise ValueError(f"no headlines returned for {ticker}")
    return headlines


def main():
    print(f"Ticker: {TICKER} | Source: Yahoo Finance (yfinance)")
    print(f"Fetched at: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    all_ok = True

    # Two separate try blocks: if news fails, we still see prices.
    # yfinance can raise many error types, so we catch them all and report.
    try:
        prices = fetch_prices(TICKER)
        print(f"\n[OK] Prices: {len(prices)} trading days in the last {DAYS} calendar days")
        print(prices.tail(5).round(2).to_string())
    except Exception as error:
        all_ok = False
        print(f"\n[FAILED] Prices: {error}")

    try:
        headlines = fetch_headlines(TICKER)
        print(f"\n[OK] Headlines: {len(headlines)}")
        for headline in headlines:
            print(f"- {headline['date']}  {headline['title']}")
    except Exception as error:
        all_ok = False
        print(f"\n[FAILED] Headlines: {error}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
