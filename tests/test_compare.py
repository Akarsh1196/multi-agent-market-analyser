import pandas as pd
import pytest

from analysis.compare import compare
from analysis.fundamentals import get_analysis
from analysis.risk import get_risk
from tests.test_team import days_ago
from tools.result import make_error, make_ok

NAMES = ("ONE.NS", "TWO.NS")
WAVE = [0.01, -0.01, 0.02, -0.015] * 80


def make_prices(changes, start=100.0, currency="INR", skip=(), last=0):
    """One price a day until `last` days ago. The days in `skip` (counted from the end) are holidays."""
    closes = [start]
    for change in changes:
        closes.append(closes[-1] * (1 + change))
    count = len(closes)
    rows = [{"date": days_ago(count - 1 - place + last), "open": close, "high": close, "low": close, "close": close, "volume": 1}
            for place, close in enumerate(closes) if count - 1 - place not in skip]
    return make_ok({"currency": currency, "adjusted": True, "rows": rows}, "Fake")


def make_company(sector="Technology", net_margin=0.2, quarter=None, profit=(100, 90)):
    metrics = dict.fromkeys(["pe_forward", "earnings_growth", "total_debt", "total_cash", "gross_margin", "operating_margin"])
    metrics |= {"pe_trailing": 20.0, "price_to_book": 3.0, "revenue_growth": 0.1, "net_margin": net_margin,
                "debt_to_equity": 0.5, "return_on_equity": 0.3}
    years = [{"year_end": "2025-03-31", "revenue": 200, "net_income": profit[0]},
             {"year_end": "2026-03-31", "revenue": 220, "net_income": profit[1]}]
    return get_analysis(make_ok({"sector": sector, "price_currency": "INR", "report_currency": "INR", "metrics": metrics,
                                 "latest_quarter": quarter or days_ago(60), "years": years}, "Fake"))


def run(first, second, companies=None):
    answer = compare(NAMES, (first, second), companies or (make_company(), make_company()))
    assert answer["ok"], answer
    return answer["data"]


def test_both_lines_start_at_100_whatever_the_price_is():
    data = run(make_prices([0.0] * 69 + [0.5], start=10), make_prices([0.0] * 69 + [-0.25], start=4000))
    assert data["rows"][0] == {"date": days_ago(70), "first": 100, "second": 100}
    assert data["rows"][-1] == {"date": days_ago(0), "first": 150, "second": 75}
    assert [stock["price"]["change"] for stock in data["stocks"]] == [50, -25]


def test_only_days_that_both_have_are_used():
    first, second = make_prices([0.01] * 100, skip=(3, 7)), make_prices([0.01] * 90, skip=(5,))
    data = run(first, second)
    days = [row["date"] for row in data["rows"]]
    assert len(days) == 91 - 3 and days[0] == days_ago(90)
    assert not {days_ago(3), days_ago(5), days_ago(7)} & set(days)
    assert data["stocks"][0]["price"]["change"] == data["stocks"][1]["price"]["change"]  # not 100 days against 90


def test_the_figures_are_the_ones_of_the_risk_agent_if_the_days_are_the_same():
    first, second = make_prices(WAVE), make_prices([-change for change in WAVE])
    data = run(first, second)
    assert len(data["rows"]) == 253
    for prices, stock in zip((first, second), data["stocks"]):
        risk = get_risk(prices, None, None)["data"]
        assert {name: stock["price"][name] for name in ("volatility", "max_drawdown", "peak_date", "low_date")} == {
            name: risk[name] for name in ("volatility", "max_drawdown", "peak_date", "low_date")}
    assert data["correlation"] == pytest.approx(-1)
    assert run(first, first)["correlation"] == 1


def test_two_currencies_get_a_note_and_no_correlation():
    data = run(make_prices(WAVE), make_prices(WAVE, currency="USD"))
    assert data["correlation"] is None
    assert data["notes"] == ["The prices are in INR and USD. Each line follows its own currency, so changes of the exchange "
                             "rate are not included."]
    assert run(make_prices(WAVE, currency=None), make_prices(WAVE, currency=None))["correlation"] is None


def test_a_price_that_never_moves_has_no_correlation():
    assert run(make_prices([0.0] * 100), make_prices(WAVE))["correlation"] is None


def test_too_few_shared_days_are_not_compared():
    answer = compare(NAMES, (make_prices(WAVE), make_prices([0.01] * 59)), (make_company(), make_company()))
    assert (answer["ok"], answer["error"]) == (False, "not enough data: only 60 trading days that both have")
    data = run(make_prices(WAVE), make_prices([0.01] * 60))
    assert data["notes"] == ["They share only 61 trading days, which is less than a year."]


def test_two_stocks_without_any_shared_day():
    answer = compare(NAMES, (make_prices(WAVE), make_prices(WAVE, last=5000)), (make_company(), make_company()))
    assert answer["error"] == "not enough data: only 0 trading days that both have"


def test_missing_prices_are_an_error_but_missing_company_numbers_are_not():
    broken = make_error("rate limit reached, try again later", "Fake")
    assert compare(NAMES, (make_prices(WAVE), broken), (make_company(), make_company())) is broken
    data = run(make_prices(WAVE), make_prices(WAVE), (broken, make_company()))
    assert data["stocks"][0]["company"] is None and data["stocks"][1]["company"]["pe_trailing"] == 20
    assert data["notes"] == ["There are no company numbers for ONE.NS."]


def test_company_figures_are_ratios_and_never_amounts():
    company = run(make_prices(WAVE), make_prices(WAVE))["stocks"][0]["company"]
    assert company == {
        "latest_quarter": days_ago(60), "is_financial": False, "made_loss": False, "pe_trailing": 20, "price_to_book": 3,
        "quarter_revenue_growth": 10, "net_margin": 20, "return_on_equity": 30, "debt_to_equity": 0.5,
        "revenue_growth": pytest.approx(10), "revenue_year_end": "2026-03-31",
        "profit_growth": pytest.approx(-10), "profit_year_end": "2026-03-31", "yearly_loss": False}


def test_a_loss_is_said_and_gets_no_growth():
    company = run(make_prices(WAVE), make_prices(WAVE), (make_company(net_margin=-0.1, profit=(100, -5)), make_company()))
    first = company["stocks"][0]["company"]
    assert (first["made_loss"], first["yearly_loss"], first["profit_growth"]) == (True, True, None)


def test_old_data_and_banks_get_a_note():
    companies = (make_company("Financial Services"), make_company(quarter=days_ago(400)))
    notes = run(make_prices(WAVE, last=30), make_prices(WAVE, last=30), companies)["notes"]
    assert notes == ["The prices are not recent: the last shared day was 30 days ago.",
                     "The company numbers of TWO.NS are not recent: its last quarter ended 400 days ago.",
                     "Margins and debt mean something else for banks and insurers, such as ONE.NS."]


def test_the_trend_uses_the_words_of_the_reports():
    data = run(make_prices([0.01] * 260), make_prices([-0.01] * 260))
    assert [stock["price"]["trend"] for stock in data["stocks"]] == ["positive", "negative"]
    assert run(make_prices([0.01] * 100), make_prices(WAVE))["stocks"][0]["price"]["trend"] is None


def test_no_figure_is_a_numpy_number_or_nan():
    def check(value):
        if isinstance(value, dict):
            return all(map(check, value.values()))
        if isinstance(value, list):
            return all(map(check, value))
        return value is None or isinstance(value, (str, bool, int)) or (isinstance(value, float) and not pd.isna(value))

    assert check(run(make_prices(WAVE), make_prices([0.0] * 300)))
