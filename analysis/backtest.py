"""Look back: what happened after our price rules gave an answer? Plain maths, no AI model.

The most important rule here: on every day, a price rule may only see the prices known by then. So the later prices
are cut off first, and then the same functions are asked that the agents use.
"""

import numpy as np

from analysis.risk import YEAR_DAYS, volatility
from analysis.technical import LONG_DAYS, SHORT_DAYS, average, percent_from, trend

MIN_MONTH_DAYS = 15  # trading days. With fewer, the stock was not traded for a part of the month
MIN_YEAR_DAYS = 200
LOOK_BACK_MONTHS = 12  # the trend rule uses 200 trading days, which are about 10 months
MIN_OTHER_MONTHS = 24  # fewer do not show what is usual for a stock
SURE = 1.96  # this many standard errors to both sides make a 95% range


def _starts(closes, length):
    """[(period, position of its first trading day)]. The first 7 letters of a day are its month, 4 are its year."""
    starts = {}
    for position, day in enumerate(closes.index):
        starts.setdefault(day[:length], position)
    return list(starts.items())


def _count_months(month):
    """2011-12 and 2012-01 are 1 apart."""
    return int(month[:4]) * 12 + int(month[5:])


def look_at_months(closes):
    """{month: (what the trend rule said on the evening before, how the price then changed in percent)}.

    The change goes from the first trading day of the month to the first one of the next month. So there is one
    day between the answer and the first price, because nobody can buy at a price that the rule still waits for.
    """
    looks, starts = {}, _starts(closes, 7)
    for (month, start), (later, end) in zip(starts, starts[1:]):
        if start < LONG_DAYS or end - start < MIN_MONTH_DAYS or _count_months(later) - _count_months(month) != 1:
            continue
        known = closes.iloc[:start]
        answer = trend(known.iloc[-1], average(known, SHORT_DAYS), average(known, LONG_DAYS))
        looks[month] = answer, percent_from(closes.iloc[end], closes.iloc[start])
    return looks


def look_at_years(closes):
    """{year: (swings in the 252 trading days before it, swings in the year)}, calculated like in the Risk agent."""
    looks, starts = {}, _starts(closes, 4)
    for (year, start), (_, end) in zip(starts, starts[1:]):
        if start <= YEAR_DAYS or end - start < MIN_YEAR_DAYS:
            continue
        before, during = closes.iloc[start - YEAR_DAYS - 1:start], closes.iloc[start - 1:end]
        looks[year] = volatility(before.pct_change().dropna()), volatility(during.pct_change().dropna())
    return looks


# The tables below have one row per stock and one column per month (or year). A change is NaN if we do not know it.


def compare_with_itself(changes, picked):
    """How much better were the picked months than a usual month of the same stock? Returns points for each column.

    Usual means the average of its other months, but without the year before. The rule made its answer from that year:
    after a good year it says "up", and the same good year would make the usual month look too good.
    """
    known = ~np.isnan(changes)
    weights = np.zeros(changes.shape)
    count = 0
    for month in range(changes.shape[1]):
        others = known.copy()
        others[:, max(0, month - LOOK_BACK_MONTHS):month + 1] = False
        size = others.sum(axis=1)
        rows = picked[:, month] & (size >= MIN_OTHER_MONTHS)
        weights[rows, month] += 1
        weights[rows] -= others[rows] / size[rows, None]
        count += rows.sum()
    # Taking away a stock's own average does not change the sum, because its weights add up to 0. It only removes noise.
    own = np.nansum(changes, axis=1, keepdims=True) / np.maximum(known.sum(axis=1, keepdims=True), 1)
    return np.nansum(weights * (changes - own), axis=0) / count


def compare_with_others(changes, picked, markets):
    """How much better were the picked stocks than all stocks of their market in that month? Points for each column."""
    known = ~np.isnan(changes)
    weights = picked.astype(float)
    for market in np.unique(markets):
        rows = markets == market
        share = picked[rows].sum(axis=0) / np.maximum(known[rows].sum(axis=0), 1)
        weights[rows] -= known[rows] * share
    return np.nansum(weights * changes, axis=0) / picked.sum()


def biggest_third(values):
    """True for the third of the stocks with the highest numbers. NaN is never one of them."""
    known = ~np.isnan(values)
    highest = np.argsort(np.where(known, -values, np.inf))[:round(known.sum() / 3)]
    return np.isin(np.arange(len(values)), highest)


def share_again(before, after):
    """Of the stocks that were picked before: which share was picked again? Returns (share, how each stock pulls it)."""
    times = before.sum(axis=1)
    again = (before & after).sum(axis=1)
    share = again.sum() / times.sum()
    return share, (again - share * times) / times.sum()


def likely_range(value, pulls):
    """The 95% range of a result. If it includes "no effect", luck is a good enough explanation.

    pulls says how much each piece of evidence pulled the result up or down. What moves together must be one piece:
    in a crash nearly all stocks fall, so a month of 60 stocks is one piece of evidence and not 60.
    """
    margin = SURE * float(np.sqrt((pulls ** 2).sum()))
    return value - margin, value + margin
