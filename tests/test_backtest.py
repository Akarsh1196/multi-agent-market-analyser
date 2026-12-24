import numpy as np
import pandas as pd
import pytest

from analysis import backtest as maths
from analysis.risk import volatility
from evaluation.random_prices import make_closes

X = np.nan


def make_days(first="2010-01-01", last="2012-12-31"):
    return pd.bdate_range(first, last).strftime("%Y-%m-%d")


def rising(days, percent=0.1):
    return pd.Series([100 * (1 + percent / 100) ** number for number in range(len(days))], index=days)


def random_closes(seed=1):
    return make_closes(seed, ["any"], "2010-01-01", "2012-12-31")[0]


# What the rules may see


def test_a_month_is_measured_from_its_first_day_to_the_first_day_of_the_next_one():
    looks = maths.look_at_months(rising(make_days()))
    assert "2010-09" not in looks and "2010-11" in looks  # 200 days of prices are needed before the first answer
    assert "2012-12" not in looks  # the first day of the next month is not there yet
    answer, change = looks["2011-03"]  # 1 March to 1 April 2011 are 23 working days
    assert answer == "up" and change == pytest.approx((1.001 ** 23 - 1) * 100)
    assert maths.look_at_months(rising(make_days(), -0.1))["2011-03"][0] == "down"


@pytest.mark.parametrize("factor", [100, 0.01])
def test_the_future_cannot_change_an_answer(factor):
    """All prices from the first day of a month on are replaced by absurd ones. The rule must not notice."""
    closes = random_closes()
    looks = maths.look_at_months(closes)
    assert {answer for answer, _ in looks.values()} == {"up", "mixed", "down"}  # so a mistake could be seen
    for month in looks:
        changed = closes.copy()
        changed[changed.index >= month] *= factor
        later = maths.look_at_months(changed)
        assert all(later[old][0] == looks[old][0] for old in looks if old <= month)


def test_the_last_price_the_rule_sees_is_not_the_first_price_of_the_change():
    closes = random_closes()
    first = next(day for day in closes.index if day >= "2011-03")
    evening = closes.index[closes.index.get_loc(first) - 1]
    changed = closes.copy()
    changed[evening] *= 0.01
    before, after = maths.look_at_months(closes)["2011-03"], maths.look_at_months(changed)["2011-03"]
    assert after[0] == "down" != before[0]  # the evening before counts for the answer
    assert after[1] == before[1]  # but not for the change


def test_correcting_old_prices_later_does_not_change_an_answer():
    """After a dividend or a split, Yahoo multiplies all older prices by the same number."""
    closes = random_closes()
    assert [look[0] for look in maths.look_at_months(closes * 0.5).values()] == [
        look[0] for look in maths.look_at_months(closes).values()]


def test_months_without_enough_trading_are_left_out():
    closes = rising(make_days())
    month = closes.index.str[:7]
    looks = maths.look_at_months(closes[month != "2011-05"])
    assert "2011-04" not in looks and "2011-05" not in looks and "2011-06" in looks  # April would end in June
    few = maths.look_at_months(closes[(month != "2011-05") | (closes.index > "2011-05-20")])
    assert "2011-05" not in few and "2011-06" in few


def test_swings_are_calculated_like_in_the_risk_agent():
    closes = random_closes()
    looks = maths.look_at_years(closes)
    assert list(looks) == ["2011"]  # 2010 has no year before it, and 2012 has no day after it
    past = closes[closes.index < "2011"]
    assert looks["2011"][0] == pytest.approx(volatility(past.iloc[-253:].pct_change().dropna()))
    changes = closes.pct_change()
    assert looks["2011"][1] == pytest.approx(volatility(changes[changes.index.str[:4] == "2011"]))


# The comparisons


def test_a_month_is_compared_with_the_other_months_of_the_stock(monkeypatch):
    monkeypatch.setattr(maths, "LOOK_BACK_MONTHS", 1)
    monkeypatch.setattr(maths, "MIN_OTHER_MONTHS", 2)
    changes = np.array([[1.0, 2, 3, 10, X]])
    picked = np.array([[False, False, True, False, False]])
    # The month before (2) is left out, so usual is the average of 1 and 10.
    assert maths.compare_with_itself(changes, picked).sum() == pytest.approx(3 - 5.5)
    # With one month more to compare with, the first month would be picked too: 1 against the average of 2, 3 and 10.
    both = np.array([[True, False, True, False, False]])
    assert maths.compare_with_itself(changes, both).sum() == pytest.approx(((3 - 5.5) + (1 - 5)) / 2)
    monkeypatch.setattr(maths, "MIN_OTHER_MONTHS", 3)  # now two other months are not enough
    assert maths.compare_with_itself(changes, both).sum() == pytest.approx(1 - 5)


def test_winners_do_not_make_the_rule_look_good():
    """One stock always wins and is always picked. Compared with itself, that is nothing special."""
    changes = np.array([[5.0] * 60, [-5.0] * 60])
    picked = np.array([[True] * 60, [False] * 60])
    assert maths.compare_with_itself(changes, picked).sum() == pytest.approx(0)
    assert maths.compare_with_others(changes, picked, np.array(["a", "a"])).sum() == pytest.approx(5)
    noise = np.random.default_rng(1).normal(0, 5, (2, 60))
    chosen = noise > 1
    plain, shifted = (maths.compare_with_itself(noise + extra, chosen) for extra in (0, np.array([[7.0], [-3.0]])))
    assert shifted == pytest.approx(plain)  # every month, so the range stays the same too


def test_a_stock_is_compared_with_its_own_market_only():
    changes = np.array([[4.0, 1], [2, 3], [50, 60], [X, 1]])
    picked = np.array([[True, False], [False, False], [False, False], [False, False]])
    pulls = maths.compare_with_others(changes, picked, np.array(["a", "a", "b", "a"]))
    assert pulls == pytest.approx([4 - 3, 0])


def test_many_stocks_in_one_month_are_one_piece_of_evidence():
    low, high = maths.likely_range(1, np.array([0.5, 0.5]))
    assert (low, high) == pytest.approx((1 - 1.96 * 0.5 ** 0.5, 1 + 1.96 * 0.5 ** 0.5))
    # Ten times the same stock is not more evidence than one, so the range must stay as wide as it was.
    changes = np.random.default_rng(1).normal(0, 5, (1, 60))
    one = maths.compare_with_itself(changes, changes > 1)
    ten = maths.compare_with_itself(np.repeat(changes, 10, axis=0), np.repeat(changes > 1, 10, axis=0))
    assert maths.likely_range(one.sum(), one) == pytest.approx(maths.likely_range(ten.sum(), ten))


def test_the_third_with_the_biggest_swings():
    assert np.flatnonzero(maths.biggest_third(np.array([1, 9, 3, 8, X, 2, 4]))).tolist() == [1, 3]
    before = np.array([[True, True], [True, False], [False, True]])
    after = np.array([[True, True], [False, False], [False, False]])
    share, pulls = maths.share_again(before, after)
    assert share == 0.5  # 2 of 4
    assert pulls == pytest.approx([(2 - 1) / 4, (0 - 0.5) / 4, (0 - 0.5) / 4])
