"""Technical numbers from daily prices. Plain maths, no AI model."""

import pandas as pd

from tools.result import make_error

RSI_DAYS = 14
SHORT_DAYS = 50
LONG_DAYS = 200
RANGE_DAYS = 60


def average(closes, days):
    """Average of the last `days` closing prices, or None if there are too few."""
    return None if len(closes) < days else float(closes.iloc[-days:].mean())


def average_line(rows, days):
    """The moving average for each day, for the chart. It starts on the first day with enough days before it."""
    closes = pd.Series([row["close"] for row in rows], dtype=float)
    values = closes.rolling(days).mean()
    return [{"date": row["date"], "value": round(value, 4)}
            for row, value in zip(rows, values.tolist()) if value == value]  # NaN is not equal to itself


def rsi(closes, days=RSI_DAYS):
    """Relative Strength Index with Wilder's smoothing: 0 (only falls) to 100 (only rises)."""
    changes = closes.diff().dropna()
    if len(changes) < days:
        return None
    gains, losses = changes.clip(lower=0), -changes.clip(upper=0)
    # Start with a simple average, then let each new day count for 1/days of the result.
    gain, loss = gains.iloc[:days].mean(), losses.iloc[:days].mean()
    for new_gain, new_loss in zip(gains.iloc[days:], losses.iloc[days:]):
        gain = (gain * (days - 1) + new_gain) / days
        loss = (loss * (days - 1) + new_loss) / days
    if gain + loss == 0:
        return None  # the price never moved, so RSI has no meaning
    return float(100 * gain / (gain + loss))


def rsi_zone(value):
    if value is None:
        return None
    return "overbought" if value >= 70 else "oversold" if value <= 30 else "neutral"


def trend(close, short, long):
    """A simple rule: up if price > 50-day > 200-day average, down if the opposite, else mixed."""
    if short is None or long is None:
        return None
    return "up" if close > short > long else "down" if close < short < long else "mixed"


def percent_from(value, base):
    """How far value is above (+) or below (-) base, in percent."""
    return None if base is None else (value / base - 1) * 100


def calculate_technical(rows):
    table = pd.DataFrame(rows)
    closes, close = table["close"], float(table["close"].iloc[-1])
    short, long = average(closes, SHORT_DAYS), average(closes, LONG_DAYS)
    recent = table.iloc[-RANGE_DAYS:] if len(table) >= RANGE_DAYS else None
    support = None if recent is None else float(recent["low"].min())
    resistance = None if recent is None else float(recent["high"].max())
    strength = rsi(closes)

    numbers = {
        "close": close,
        "average_50": short,
        "average_200": long,
        "percent_from_average_50": percent_from(close, short),
        "percent_from_average_200": percent_from(close, long),
        "rsi": strength,
        "support": support,
        "resistance": resistance,
        # Measured from today's price, because people say "support is 20% below the price".
        "support_percent_from_close": None if support is None else percent_from(support, close),
        "resistance_percent_from_close": None if resistance is None else percent_from(resistance, close),
    }
    return {
        "last_date": rows[-1]["date"],
        "trend": trend(close, short, long),
        "rsi_zone": rsi_zone(strength),
        **{name: None if value is None else round(value, 2) for name, value in numbers.items()},
    }


def get_technical(prices):
    """prices is the result of tools.prices.get_prices(). Keeps its source and time."""
    if not prices["ok"]:
        return prices
    rows = prices["data"]["rows"]
    if len(rows) <= RSI_DAYS:
        return make_error(f"not enough data: only {len(rows)} days of prices", prices["source"])
    return {**prices, "data": {"currency": prices["data"]["currency"], **calculate_technical(rows)}}
