"""Three made-up companies for the public demo, because Yahoo's data is for personal use only.

Nothing here is real: the prices are a random walk between chosen points, and we wrote the headlines and the company
numbers ourselves. The answers have the same shape as those of our data tools, so the same calculations and agents
work with them.
"""

import numpy as np
import pandas as pd

SOURCE = "Made-up demo data"
EXCHANGE = "Made-up exchange"
CURRENCY = "INR"
MARKET_NAME = "Demo Index"  # made up too
FIRST_DAY, LAST_DAY = "2024-12-24", "2026-12-24"
YEAR_ENDS = ("2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31")
LATEST_QUARTER = "2026-09-30"
BILLION, MILLION = 1e9, 1e6

# points: (place in the two years from 0 to 1, price). wobble: how much the price jumps each day on its own.
# Amounts are in billions, shares in millions. "last_12_months" and "next_year_profit" belong to the P/E figures.
MARKET = {"points": [(0, 21400), (0.45, 23900), (0.62, 22600), (1, 25300)], "wobble": 0.008}
COMPANIES = {
    "BRIND.DEM": {  # everything points the same way
        "name": "Brindlewick Foods Limited", "sector": "Consumer Defensive", "seed": 11,
        "points": [(0, 780), (0.3, 905), (0.42, 850), (0.75, 1040), (0.84, 1005), (1, 1182)],
        "wobble": 0.009, "beta": 0.6, "volume": 900_000, "shares": 120,
        "revenue": [41.2, 45.9, 51.0, 57.6], "net_income": [3.3, 3.9, 4.5, 5.3],
        "last_12_months": {"revenue": 61.0, "net_income": 5.7}, "next_year_profit": 6.4,
        "quarter_revenue_growth": 0.135, "quarter_eps_growth": 0.16,
        "debt": 4.2, "cash": 9.6, "equity": 29.0, "gross_margin": 0.372, "operating_margin": 0.131,
        "headlines": [
            ("2026-12-22", "Brindlewick Foods wins five-year supply deal with a large supermarket chain",
             "The snack maker will deliver to 1,400 shops from March. It is the biggest contract in the history of Brindlewick Foods."),
            ("2026-12-17", "Brindlewick opens second bakery and creates 600 jobs",
             "The new plant raises the baking capacity of Brindlewick Foods by a quarter."),
            ("2026-12-11", "Brindlewick Foods raises its sales forecast for the year",
             "Strong demand in November lifted the plan, Brindlewick Foods said. It did not change its profit forecast."),
            ("2026-12-04", "Healthy snacks lift sales at Brindlewick Foods",
             "Demand for the oat range grew strongly, the company told investors at its yearly meeting."),
            ("2026-11-27", "Wheat price rises squeeze bakers, Brindlewick among them",
             "Higher wheat prices put pressure on margins across the industry. Brindlewick Foods warned that it can pass on only a part."),
            ("2026-11-19", "Brindlewick to publish its first sustainability report",
             "The report of Brindlewick Foods will cover packaging, water and energy."),
            ("2026-11-12", "Brindlewick Foods beats expectations as quarterly profit jumps",
             "Revenue of Brindlewick Foods rose 13.5% in the September quarter and profit per share rose 16%."),
            ("2026-11-05", "Brindlewick names new head of exports",
             "The manager joins Brindlewick Foods from a rival in January."),
            ("2026-10-28", "Brindlewick Foods expands into three new countries",
             "The first deliveries started in October, and early orders are strong."),
            ("2026-10-15", "Brindlewick recalls one batch of biscuits over a labelling mistake",
             "A nut warning was missing on the packs. Brindlewick Foods said that nobody was harmed."),
        ],
    },
    "QUORV.DEM": {  # bad news that a report must not hide: losses, debt and a falling price
        "name": "Quorvane Motors Limited", "sector": "Consumer Cyclical", "seed": 23,
        "points": [(0, 612), (0.12, 655), (0.4, 430), (0.52, 468), (0.8, 236), (0.9, 249), (1, 181)],
        "wobble": 0.027, "beta": 1.5, "volume": 5_200_000, "shares": 310,
        "revenue": [18.0, 27.0, 33.0, 35.5], "net_income": [-6.1, -7.4, -6.9, -8.2],
        "last_12_months": {"revenue": 36.2, "net_income": -8.9}, "next_year_profit": None,
        "quarter_revenue_growth": 0.031, "quarter_eps_growth": None,
        "debt": 48.0, "cash": 11.0, "equity": 14.0, "gross_margin": 0.058, "operating_margin": -0.212,
        "headlines": [
            ("2026-12-23", "Quorvane Motors shares slump after delay of its new electric van",
             "The van will come nine months later than planned, because a supplier of batteries went bankrupt."),
            ("2026-12-18", "Quorvane Motors cuts 900 jobs to save cash",
             "Every tenth job at Quorvane Motors will go. The factory will work in one shift from February."),
            ("2026-12-10", "Quorvane in talks with its banks about later repayments",
             "Quorvane Motors has to repay a large loan next year. The talks are at an early stage, the company said."),
            ("2026-12-02", "City of Quillhaven orders 120 electric buses from Quorvane Motors",
             "It is the first big order for buses of Quorvane Motors. Deliveries are planned for the summer."),
            ("2026-11-24", "Quorvane Motors recalls 8,000 cars because of a brake fault",
             "The repair is free for owners. Quorvane Motors did not say what the recall means for its results."),
            ("2026-11-13", "Quorvane Motors posts wider loss as sales growth stalls",
             "Revenue rose only 3.1% in the September quarter, while the loss of Quorvane Motors grew."),
            ("2026-11-03", "Quorvane shows a prototype with a longer range at a trade fair",
             "Quorvane Motors did not name a price or a date for the new car."),
        ],
    },
    "NIMBR.DEM": {  # the areas disagree: a growing company with a falling price, and only a few headlines
        "name": "Nimbrel Software Limited", "sector": "Technology", "seed": 37,
        "points": [(0, 2380), (0.25, 2790), (0.5, 3120), (0.7, 2560), (0.82, 2640), (1, 2075)],
        "wobble": 0.014, "beta": 1.1, "volume": 1_600_000, "shares": 250,
        "revenue": [88.0, 102.0, 119.0, 131.0], "net_income": [15.0, 17.6, 20.5, 22.4],
        "last_12_months": {"revenue": 136.5, "net_income": 23.3}, "next_year_profit": 25.0,
        "quarter_revenue_growth": 0.084, "quarter_eps_growth": 0.071,
        "debt": 9.0, "cash": 41.0, "equity": 96.0, "gross_margin": 0.614, "operating_margin": 0.226,
        "headlines": [
            ("2026-12-21", "Nimbrel Software falls to its lowest price of the year as investors worry about AI rivals",
             "New tools from smaller rivals do parts of the same work for less money, analysts say about Nimbrel Software."),
            ("2026-12-14", "Nimbrel Software signs hospital group as a new customer",
             "The contract of Nimbrel Software covers 60 hospitals and runs for four years."),
            ("2026-12-03", "Nimbrel moves its head office to a smaller building",
             "Most employees of Nimbrel Software work from home for a part of the week."),
            ("2026-11-10", "Nimbrel Software grows more slowly but stays profitable",
             "Revenue of Nimbrel Software rose 8.4% in the September quarter, and profit per share rose 7.1%."),
        ],
    },
}
MARKET_SEED = 5


def _walk(points, moves):
    """Prices that jump with the given daily moves but still meet every chosen point."""
    places, prices = zip(*points)
    line = np.linspace(0, 1, len(moves))
    noise = np.cumsum(moves)
    return np.exp(np.interp(line, places, np.log(prices)) + noise - np.interp(line, places, np.interp(places, line, noise)))


def _make_rows(closes, random, days, wobble, volume):
    """Open, high, low and volume that fit the closing prices."""
    count = len(closes)
    opens = np.concatenate([closes[:1], closes[:-1]]) * np.exp(random.normal(0, wobble / 4, count))
    highs = np.maximum(opens, closes) * (1 + np.abs(random.normal(0, wobble / 3, count)))
    lows = np.minimum(opens, closes) * (1 - np.abs(random.normal(0, wobble / 3, count)))
    volumes = volume * np.exp(random.normal(0, 0.35, count))
    return [{"date": day, "open": round(float(a), 2), "high": round(float(b), 2), "low": round(float(c), 2),
             "close": round(float(d), 2), "volume": float(round(e, -2))}
            for day, a, b, c, d, e in zip(days, opens, highs, lows, closes, volumes)]


def make_all_prices():
    """{ticker: rows} and the rows of the made-up market. The seeds are fixed, so every run gives the same prices."""
    days = [day.strftime("%Y-%m-%d") for day in pd.bdate_range(FIRST_DAY, LAST_DAY)]
    random = np.random.default_rng(MARKET_SEED)
    market_moves = random.normal(0, MARKET["wobble"], len(days))
    market = _make_rows(_walk(MARKET["points"], market_moves), random, days, MARKET["wobble"], 250 * MILLION)
    prices = {}
    for ticker, company in COMPANIES.items():
        random = np.random.default_rng(company["seed"])
        moves = company["beta"] * market_moves + random.normal(0, company["wobble"], len(days))
        prices[ticker] = _make_rows(_walk(company["points"], moves), random, days, company["wobble"], company["volume"])
    return prices, market


def make_fundamentals(company, price):
    """The same shape as tools/fundamentals.py. The ratios follow from the amounts, so that they fit together."""
    year = company["last_12_months"]
    shares = company["shares"] * MILLION
    profit, planned = year["net_income"] * BILLION, company["next_year_profit"]
    metrics = {
        "market_cap": price * shares,
        "pe_trailing": price / (profit / shares) if profit > 0 else None,
        "pe_forward": price / (planned * BILLION / shares) if planned else None,
        "price_to_book": price / (company["equity"] * BILLION / shares),
        "revenue": year["revenue"] * BILLION,
        "revenue_growth": company["quarter_revenue_growth"],
        "earnings_growth": company["quarter_eps_growth"],
        "total_debt": company["debt"] * BILLION,
        "total_cash": company["cash"] * BILLION,
        "debt_to_equity": company["debt"] / company["equity"],
        "gross_margin": company["gross_margin"],
        "operating_margin": company["operating_margin"],
        "net_margin": year["net_income"] / year["revenue"],
        "return_on_equity": year["net_income"] / company["equity"],
    }
    return {
        "sector": company["sector"], "price_currency": CURRENCY, "report_currency": CURRENCY,
        "latest_quarter": LATEST_QUARTER, "metrics": metrics,
        "missing": [name for name, value in metrics.items() if value is None],
        "years": [{"year_end": day, "revenue": revenue * BILLION, "net_income": income * BILLION}
                  for day, revenue, income in zip(YEAR_ENDS, company["revenue"], company["net_income"])],
    }


def make_news(company, until=LAST_DAY):
    headlines = [{"date": day, "title": title, "summary": summary, "publisher": "Made-up news", "url": None}
                 for day, title, summary in company["headlines"] if day <= until]
    return {"headlines": headlines, "found": len(headlines), "related": len(headlines)}
