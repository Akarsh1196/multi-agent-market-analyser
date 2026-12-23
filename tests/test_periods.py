import pytest

from analysis.periods import day_change, find_periods, first_day


def make_rows(prices, volume=100):
    return [{"date": date, "close": close, "volume": volume} for date, close in prices.items()]


@pytest.mark.parametrize("last, months, first", [
    ("2026-12-22", 1, "2026-11-22"),
    ("2026-05-31", 3, "2026-02-28"),  # there is no 31 February
    ("2026-01-15", 12, "2025-01-15"),
])
def test_a_period_counts_back_from_the_last_price(last, months, first):
    assert first_day(last, months) == first


def test_the_numbers_match_a_hand_calculation():
    rows = make_rows({"2026-09-01": 50, "2026-11-20": 90, "2026-11-23": 80, "2026-12-01": 120, "2026-12-22": 100})
    month, three, everything = find_periods(rows)
    assert (month["months"], month["first_date"]) == (1, "2026-11-23")  # 22 November was a Sunday
    assert (month["change"], month["percent"], month["high"], month["low"], month["average"]) == (20, 25, 120, 80, 100)
    assert (three["months"], three["first_date"], three["percent"]) == (3, "2026-11-20", 11.1111)
    assert (everything["months"], everything["first_date"], everything["low"]) == (None, "2026-09-01", 50)


def test_a_young_stock_gets_no_period_that_it_is_too_young_for():
    rows = make_rows({"2026-11-25": 10, "2026-12-22": 11})
    assert [period["months"] for period in find_periods(rows)] == [None]


def test_the_volume_of_the_last_day_is_left_out_because_the_market_may_still_be_open():
    rows = make_rows({"2026-12-18": 1, "2026-12-19": 1, "2026-12-21": 1, "2026-12-22": 1})
    for row, volume in zip(rows, [300, None, 500, 7]):
        row["volume"] = volume
    period = find_periods(rows)[-1]
    assert (period["volume_average"], period["volume_high"]) == (400, 500)
    period = find_periods(rows[-1:])[-1]
    assert (period["volume_average"], period["volume_high"], period["change"]) == (None, None, 0)


def test_the_change_since_the_day_before():
    assert day_change(make_rows({"a": 200, "b": 190})) == {"day_change": -10, "day_percent": -5}
    assert day_change(make_rows({"a": 200})) == {"day_change": None, "day_percent": None}


def test_a_price_of_zero_gives_no_percent():
    assert day_change(make_rows({"a": 0, "b": 5})) == {"day_change": 5, "day_percent": None}
