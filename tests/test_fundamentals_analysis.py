import pytest

from analysis.fundamentals import compare_pace, get_analysis, growth, yearly_changes
from tools.fundamentals import METRICS


def make_fundamentals(years=(), **changes):
    """A made-up company. Change any field or metric by name."""
    metrics = dict.fromkeys(METRICS)
    data = {
        "sector": "Technology", "price_currency": "INR", "report_currency": "INR",
        "latest_quarter": "2026-09-30", "years": list(years),
    }
    for name, value in changes.items():
        (metrics if name in METRICS else data)[name] = value
    return {"ok": True, "error": None, "source": "Fake", "fetched_at": "now", "data": {**data, "metrics": metrics}}


def make_years(*revenues):
    return [
        {"year_end": f"{2023 + i}-03-31", "revenue": revenue, "net_income": None}
        for i, revenue in enumerate(revenues)
    ]


def test_growth_matches_hand_calculations():
    assert growth(100, 125) == pytest.approx(25)
    assert growth(100, 121, years=2) == pytest.approx(10)  # 100 -> 110 -> 121
    assert growth(100, 80) == pytest.approx(-20)


@pytest.mark.parametrize("old, new", [(None, 5), (5, None), (0, 5), (-5, 5), (5, -5)])
def test_growth_without_a_useful_meaning_is_none(old, new):
    assert growth(old, new) is None


def test_yearly_changes():
    result = yearly_changes(make_years(100, 110, 121), "revenue")
    assert result["latest"] == 121 and result["year_end"] == "2025-03-31" and result["years"] == 2
    assert result["one_year"] == pytest.approx(10) and result["per_year"] == pytest.approx(10)


@pytest.mark.parametrize(
    "one_year, average, pace",
    [(1.35, 5.30, "slower"), (15.06, 7.70, "faster"), (5, 5.9, "about the same"), (-2, 5, None), (3, None, None)],
)
def test_latest_rise_is_compared_with_the_average(one_year, average, pace):
    assert compare_pace(one_year, average) == pace


def test_a_missing_year_is_not_called_one_year_growth():
    result = yearly_changes(make_years(100, None, 121), "revenue")
    assert result["one_year"] is None and result["per_year"] == pytest.approx(10)


def test_no_years_gives_no_numbers():
    assert not any(yearly_changes([], "revenue").values())


def test_years_without_a_rise_are_listed():
    result = yearly_changes(make_years(100, 90, 120, 130), "revenue")
    assert result["no_rise"] == ["2024-03-31"] and result["compared"] == 3
    assert yearly_changes(make_years(100, None, 121), "revenue")["compared"] == 0


def test_fractions_become_percent_and_cash_is_compared_with_debt():
    data = get_analysis(make_fundamentals(net_margin=0.25, total_debt=30, total_cash=100))["data"]
    assert data["net_margin"] == 25 and data["cash_minus_debt"] == 70 and data["made_loss"] is False


def test_price_to_book_needs_one_currency():
    assert get_analysis(make_fundamentals(price_to_book=3))["data"]["price_to_book"] == 3
    assert get_analysis(make_fundamentals(price_to_book=3, report_currency="TWD"))["data"]["price_to_book"] is None


def test_quarter_revenue_growth_needs_yearly_revenue_as_a_check():
    assert get_analysis(make_fundamentals(revenue_growth=0.8))["data"]["quarter_revenue_growth"] is None
    data = get_analysis(make_fundamentals(make_years(100, 110), revenue_growth=0.08))["data"]
    assert data["quarter_revenue_growth"] == pytest.approx(8)


def test_negative_ratios_are_dropped_and_a_loss_is_marked():
    data = get_analysis(make_fundamentals(pe_trailing=-4, net_margin=-0.1))["data"]
    assert data["pe_trailing"] is None and data["made_loss"] is True


def test_failed_tool_result_is_passed_on():
    failed = {"ok": False, "error": "no internet"}
    assert get_analysis(failed) is failed
