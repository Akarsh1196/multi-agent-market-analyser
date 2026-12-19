"""Risk numbers from daily prices. Plain maths, no AI model."""

import pandas as pd

from tools.result import make_error

YEAR_DAYS = 252  # trading days in one year
MIN_DAYS = 60  # fewer days than this would give unreliable numbers

# Which market index to compare with, by ticker ending. No ending means a US stock.
MARKETS = {"NS": ("^NSEI", "Nifty 50"), "BO": ("^BSESN", "Sensex"), "": ("^GSPC", "S&P 500")}


def find_market(ticker):
    """Return (index ticker, index name), or None if we have no index for this exchange."""
    return MARKETS.get(ticker.partition(".")[2])


def volatility(returns):
    """How much daily returns jump around, as a yearly percentage."""
    return float(returns.std() * YEAR_DAYS**0.5 * 100)


def max_drawdown(closes):
    """The biggest fall from a peak to a later low: (percent, peak date, low date)."""
    falls = closes / closes.cummax() - 1
    low_date = falls.idxmin()
    peak_date = closes.loc[:low_date].idxmax()
    return float(falls.min() * 100), peak_date, low_date


def change_between(closes, first_day, last_day):
    """Percent change between two dates. On a holiday the last close before it is used."""
    first, last = closes.loc[:first_day], closes.loc[:last_day]
    if first.empty:
        return None
    return float((last.iloc[-1] / first.iloc[-1] - 1) * 100)


def beta_and_correlation(stock, market):
    """Compare the daily returns of the stock with the market, using only days that both have."""
    both = pd.concat([stock, market], axis=1, join="inner").pct_change().dropna()
    if len(both) < MIN_DAYS:
        return None, None
    stock_returns, market_returns = both.iloc[:, 0], both.iloc[:, 1]
    beta = stock_returns.cov(market_returns) / market_returns.var()
    return float(beta), float(stock_returns.corr(market_returns))


def _last_year(prices):
    closes = pd.Series({row["date"]: row["close"] for row in prices["data"]["rows"]})
    return closes.iloc[-(YEAR_DAYS + 1):]  # one extra day, because 252 changes need 253 prices


def get_risk(prices, market, market_name):
    """prices and market are results of get_prices(). market can be None or failed: then beta is missing."""
    if not prices["ok"]:
        return prices
    closes = _last_year(prices)
    if len(closes) <= MIN_DAYS:
        return make_error(f"not enough data: only {len(closes)} days of prices", prices["source"])

    fall, peak_date, low_date = max_drawdown(closes)
    beta = correlation = market_volatility = market_change = None
    if market and market["ok"]:
        market_closes = _last_year(market)
        beta, correlation = beta_and_correlation(closes, market_closes)
        if beta is not None:
            market_volatility = volatility(market_closes.pct_change().dropna())
            # The same dates as the stock's fall. The market's own biggest fall can be on other dates.
            market_change = change_between(market_closes, peak_date, low_date)

    numbers = {
        "volatility": volatility(closes.pct_change().dropna()),
        "market_volatility": market_volatility,
        "max_drawdown": fall,
        "market_change_same_dates": market_change,
        "percent_from_peak": float((closes.iloc[-1] / closes.max() - 1) * 100),
        "beta": beta,
        # Beta 1.27 means 27% more movement than the market, 0.78 means 22% less.
        "beta_percent_from_market": None if beta is None else (abs(beta) - 1) * 100,
        "correlation": correlation,
    }
    data = {
        "market_name": market_name,
        "first_date": closes.index[0],
        "last_date": closes.index[-1],
        "peak_date": peak_date,
        "low_date": low_date,
        **{name: None if value is None else round(value, 2) for name, value in numbers.items()},
    }
    return {**prices, "data": data}
