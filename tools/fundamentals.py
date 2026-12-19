"""Company numbers: valuation, growth, debt and margins."""

from datetime import datetime, timezone

from tools.cache import cached_fetch
from tools.result import NotEnoughData, clean_number
from tools.text import clean_text
from tools.yahoo import SOURCE, yf

CACHE_SECONDS = 24 * 60 * 60

# Our name -> Yahoo's name. Growth compares the latest quarter with the same quarter a year earlier.
# Margins, revenue and return_on_equity cover the last 12 months. Margins, growth and return_on_equity are fractions: 0.25 means 25%.
METRICS = {
    "market_cap": "marketCap",
    "pe_trailing": "trailingPE",
    "pe_forward": "forwardPE",
    "price_to_book": "priceToBook",
    "revenue": "totalRevenue",
    "revenue_growth": "revenueGrowth",
    "earnings_growth": "earningsGrowth",  # this is profit per share
    "total_debt": "totalDebt",
    "total_cash": "totalCash",
    "debt_to_equity": "debtToEquity",
    "gross_margin": "grossMargins",
    "operating_margin": "operatingMargins",
    "net_margin": "profitMargins",
    "return_on_equity": "returnOnEquity",
}


def _read_metrics(info):
    metrics = {name: clean_number(info.get(yahoo_name)) for name, yahoo_name in METRICS.items()}
    if metrics["debt_to_equity"] is not None:
        metrics["debt_to_equity"] /= 100  # Yahoo sends 9.83 for 9.83%; we store 0.0983
    if metrics["gross_margin"] == 0:
        metrics["gross_margin"] = None  # Yahoo sends 0 for banks, where it does not apply
    return metrics


def _read_years(table):
    """Yearly revenue and net income, oldest first."""
    years = []
    for day in sorted(table.columns):
        row = {"year_end": day.strftime("%Y-%m-%d")}
        for name, yahoo_name in [("revenue", "Total Revenue"), ("net_income", "Net Income")]:
            row[name] = clean_number(table.at[yahoo_name, day]) if yahoo_name in table.index else None
        if row["revenue"] is not None or row["net_income"] is not None:
            years.append(row)
    return years


def _read_date(seconds):
    seconds = clean_number(seconds)
    return None if seconds is None else datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%d")


def _download_fundamentals(ticker):
    stock = yf.Ticker(ticker)
    info = stock.info
    metrics = _read_metrics(info)
    years = _read_years(stock.financials)
    if not years and all(value is None for value in metrics.values()):
        raise NotEnoughData("no company numbers found")
    return {
        "sector": clean_text(info.get("sector")) or None,
        # These can differ: some companies trade in one currency and report in another.
        "price_currency": clean_text(info.get("currency")) or None,
        "report_currency": clean_text(info.get("financialCurrency")) or None,
        "latest_quarter": _read_date(info.get("mostRecentQuarter")),
        "metrics": metrics,
        "missing": [name for name, value in metrics.items() if value is None],
        "years": years,
    }


def get_fundamentals(ticker):
    """Return company numbers. Anything Yahoo does not have is None and listed in "missing"."""
    return cached_fetch(f"fundamentals-{ticker}", CACHE_SECONDS, SOURCE, _download_fundamentals, ticker)
