"""Daily prices (OHLCV) for one stock."""

from datetime import datetime, timedelta, timezone

from tools.cache import cached_fetch
from tools.result import NotEnoughData, clean_number
from tools.text import clean_text
from tools.yahoo import SOURCE, yf

CACHE_SECONDS = 15 * 60


def _download_prices(ticker, days):
    stock = yf.Ticker(ticker)
    start = (datetime.now(timezone.utc) - timedelta(days=days)).date()
    table = stock.history(start=start, timeout=10)

    rows = []
    for day, row in table.iterrows():
        prices = {name.lower(): clean_number(row[name]) for name in ["Open", "High", "Low", "Close"]}
        if None in prices.values():
            continue  # a day with missing prices cannot be used
        rows.append({"date": day.strftime("%Y-%m-%d"), **prices, "volume": clean_number(row["Volume"])})

    if not rows:
        raise NotEnoughData("no prices found")
    return {
        "currency": clean_text(stock.history_metadata.get("currency")) or None,
        "adjusted": True,  # yfinance corrects old prices for splits and dividends
        "rows": rows,
    }


def get_prices(ticker, days=730):
    """Return about two years of daily prices by default, oldest first."""
    return cached_fetch(f"prices-{ticker}-{days}", CACHE_SECONDS, SOURCE, _download_prices, ticker, days)
