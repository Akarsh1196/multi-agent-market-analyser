"""Change, highest, lowest and average price for each time range on the website. Plain maths, no AI model."""

import pandas as pd

from analysis.technical import percent_from

MONTHS = (1, 3, 6, 12)
OLD_PRICE_DAYS = 7  # longer than a weekend with holidays, so the stock is probably not traded now
OLD_QUARTER_DAYS = 270  # even companies that report only twice a year have newer numbers than this


def first_day(last_date, months):
    """The same day some months earlier. 31 May minus 3 months is the end of February."""
    return str((pd.Timestamp(last_date) - pd.DateOffset(months=months)).date())


def summarize(rows, months):
    closes = [row["close"] for row in rows]
    # The market may still be open on the last day, so its volume is not compared with full days.
    volumes = [row["volume"] for row in rows[:-1] if row["volume"] is not None]
    numbers = {
        "change": closes[-1] - closes[0],
        "percent": percent_from(closes[-1], closes[0]),
        "high": max(closes),
        "low": min(closes),
        "average": sum(closes) / len(closes),
        "volume_high": max(volumes) if volumes else None,
        "volume_average": sum(volumes) / len(volumes) if volumes else None,
    }
    return {"months": months, "first_date": rows[0]["date"],
            **{name: None if value is None else round(value, 4) for name, value in numbers.items()}}


def find_periods(rows):
    """One summary per time range that the stock is old enough for, then one of all prices (months is None)."""
    starts = {months: first_day(rows[-1]["date"], months) for months in MONTHS}
    parts = [([row for row in rows if row["date"] >= start], months)
             for months, start in starts.items() if rows[0]["date"] <= start]
    return [summarize(part, months) for part, months in [*parts, (rows, None)]]


def day_change(rows):
    """The last closing price against the one of the trading day before."""
    if len(rows) < 2:
        return {"day_change": None, "day_percent": None}
    last, before = rows[-1]["close"], rows[-2]["close"]
    percent = percent_from(last, before)
    return {"day_change": round(last - before, 4), "day_percent": None if percent is None else round(percent, 4)}
