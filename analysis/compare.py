"""Two stocks side by side. Plain maths, no AI model, and no winner.

Price figures use only the days on which both were traded, so that no stock gets an easier time.
Company figures are ratios and percentages, because amounts in two currencies cannot be compared.
"""

import pandas as pd

from analysis.periods import OLD_PRICE_DAYS, OLD_QUARTER_DAYS
from analysis.risk import MIN_DAYS, YEAR_DAYS, max_drawdown, volatility
from analysis.signals import TRENDS
from analysis.technical import get_technical, percent_from
from tools.news import days_since
from tools.result import make_error

START = 100
COMPANY_FIGURES = ("latest_quarter", "is_financial", "made_loss", "pe_trailing", "price_to_book",
                   "quarter_revenue_growth", "net_margin", "return_on_equity", "debt_to_equity")


def shared_days(first, second):
    """The closing prices of both on the days that both have: at most a year, the oldest first."""
    closes = [pd.Series({row["date"]: row["close"] for row in prices["data"]["rows"]}, dtype=float)
              for prices in (first, second)]
    table = pd.concat(closes, axis=1, join="inner", keys=["first", "second"]).sort_index()
    return table.iloc[-(YEAR_DAYS + 1):]


def describe_price(closes, prices):
    """What one stock did on the shared days. Only the trend comes from all of its own days, as in a report."""
    fall, peak_date, low_date = max_drawdown(closes)
    technical = get_technical(prices)
    return {
        "currency": prices["data"]["currency"],
        "change": round(percent_from(closes.iloc[-1], closes.iloc[0]), 2),
        "volatility": round(volatility(closes.pct_change().dropna()), 2),
        "max_drawdown": round(fall, 2),
        "peak_date": peak_date,
        "low_date": low_date,
        "trend": TRENDS.get(technical["data"]["trend"]) if technical["ok"] else None,
    }


def describe_company(analysis):
    """analysis is the result of analysis.fundamentals.get_analysis(). None if there are no company numbers."""
    if not analysis["ok"]:
        return None
    data = analysis["data"]
    return {**{name: data[name] for name in COMPANY_FIGURES},
            "revenue_growth": data["revenue"]["one_year"], "revenue_year_end": data["revenue"]["year_end"],
            "profit_growth": data["net_income"]["one_year"], "profit_year_end": data["net_income"]["year_end"],
            "yearly_loss": (data["net_income"]["latest"] or 0) < 0}


def find_notes(names, table, prices, companies):
    """What a reader must know before comparing. Python writes it, so it is never left out."""
    notes = []
    currencies = [item["currency"] for item in prices]
    if currencies[0] != currencies[1]:
        notes.append(f"The prices are in {currencies[0] or 'an unknown currency'} and {currencies[1] or 'an unknown currency'}. "
                     "Each line follows its own currency, so changes of the exchange rate are not included.")
    if len(table) <= YEAR_DAYS:
        notes.append(f"They share only {len(table)} trading days, which is less than a year.")
    if (days := days_since(table.index[-1])) > OLD_PRICE_DAYS:
        notes.append(f"The prices are not recent: the last shared day was {days} days ago.")
    for name, company in zip(names, companies):
        if company is None:
            notes.append(f"There are no company numbers for {name}.")
        elif not company["latest_quarter"]:
            notes.append(f"The company numbers of {name} have no date, so they may be old.")
        elif (days := days_since(company["latest_quarter"])) > OLD_QUARTER_DAYS:
            notes.append(f"The company numbers of {name} are not recent: its last quarter ended {days} days ago.")
    if banks := [name for name, company in zip(names, companies) if company and company["is_financial"]]:
        notes.append(f"Margins and debt mean something else for banks and insurers, such as {' and '.join(banks)}.")
    return notes


def compare(names, prices, analyses):
    """Each argument has two entries: tickers, results of get_prices() and results of get_analysis()."""
    if failed := next((item for item in prices if not item["ok"]), None):
        return failed
    table = shared_days(*prices)
    if len(table) <= MIN_DAYS:
        return make_error(f"not enough data: only {len(table)} trading days that both have", prices[0]["source"])
    described = [describe_price(table[name], item) for name, item in zip(table, prices)]
    companies = [describe_company(item) for item in analyses]
    # Two markets in different time zones never see the same news on the same day, so this figure would mislead.
    is_same_market = described[0]["currency"] == described[1]["currency"] is not None
    returns = table.pct_change().dropna()
    correlation = returns["first"].corr(returns["second"]) if is_same_market else None
    lines = (table / table.iloc[0] * START).round(2)
    return {**prices[0], "data": {
        "rows": [{"date": day, "first": first, "second": second} for day, first, second in lines.itertuples()],
        "correlation": None if correlation is None or pd.isna(correlation) else round(float(correlation), 2),
        "stocks": [{"price": price, "company": company} for price, company in zip(described, companies)],
        "notes": find_notes(names, table, described, companies),
    }}
