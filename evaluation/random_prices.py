"""Made-up prices in which every change is pure chance, so no rule can work. They test the backtest itself.

Only the habits are like real ones: calm and wild months, days on which all stocks fall, and sometimes a big jump.
"""

import numpy as np
import pandas as pd

from analysis.risk import YEAR_DAYS

MARKET_SWINGS, OWN_SWINGS, GROWTH = 0.17, 0.25, 0.08  # for one year. Together the swings of a stock are about 30%


def _jumps(chance, size):
    """Random numbers with an average size of 1 that are sometimes very big, like on real markets."""
    return chance.standard_t(5, size) / (5 / 3) ** 0.5


def make_closes(seed, markets, first_day, last_day):
    """One series of closing prices for each entry in markets. Stocks of the same market move partly together."""
    chance = np.random.default_rng(seed)
    days = pd.bdate_range(first_day, last_day).strftime("%Y-%m-%d")
    size, daily = len(days), YEAR_DAYS ** -0.5
    wild = np.repeat(chance.lognormal(-0.16, 0.4, size // 21 + 1), 21)[:size]  # each month is calmer or wilder
    everyone = _jumps(chance, size)  # what moves both markets
    moves = {name: (everyone / 2 + _jumps(chance, size) * 0.87) * wild * MARKET_SWINGS * daily
             for name in sorted(set(markets))}
    closes = []
    for name in markets:
        changes = GROWTH / YEAR_DAYS + moves[name] + _jumps(chance, size) * wild * OWN_SWINGS * daily
        closes.append(pd.Series(100 * np.exp(np.cumsum(changes)), index=days))
    return closes
