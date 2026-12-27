import json

import pytest

from agents.facts import change, money
from agents.fundamentals_agent import describe_facts, run_fundamentals_agent
from analysis.fundamentals import get_analysis
from tests.fakes import FakeLLM
from tests.test_fundamentals_analysis import make_fundamentals, make_years


def describe(*args, **changes):
    return describe_facts(get_analysis(make_fundamentals(*args, **changes))["data"])


def make_answer(overview):
    part = "This part has no figures."
    return json.dumps({"overview": overview, "valuation": part, "growth": part, "debt": part, "margins": part})


@pytest.mark.parametrize(
    "value, text",
    [(2670210000000, "2.67 trillion INR"), (5e9, "5.00 billion INR"), (-2.5e6, "-2.50 million INR"),
     (900, "900.00 INR"), (None, "not enough data")],
)
def test_money(value, text):
    assert money(value, "INR") == text


def test_change_says_the_direction():
    assert change(-4.5, "before") == "4.50% lower than before"
    assert change(None, "before") == "not enough data"


def test_growth_and_cash_are_described():
    text = describe(make_years(100e9, 110e9, 121e9), total_debt=30e9, total_cash=100e9)
    assert "Revenue in the year to 2025-03-31: 121.00 billion INR. This is 10.00% higher than the year before" in text
    assert "Over 2 years it was on average 10.00% higher than the previous year. It rose in 2 of the last 2 years" in text
    assert "cash is larger by 70.00 billion INR" in text


def test_company_without_any_numbers_is_described_as_missing():
    text = describe()
    assert "None" not in text and text.count("not enough data") == 15


def test_loss_and_bank_are_explained():
    assert "does not apply, because the company made a loss" in describe(net_margin=-0.1)
    assert "Borrowing is part of its normal business" in describe(sector="Financial Services")
    assert "Borrowing is part" not in describe()


def test_expected_profit_direction_is_decided_in_python():
    assert "expect profit per share to rise" in describe(pe_trailing=20, pe_forward=15)
    assert "expect profit per share to fall" in describe(pe_trailing=15, pe_forward=20)


def test_wrong_figure_or_direction_is_rejected():
    analysis = get_analysis(make_fundamentals(earnings_growth=-0.15))
    llm = FakeLLM(make_answer("Profit per share grew by 15%."), make_answer("Profit per share fell by 15%."))
    answer = run_fundamentals_agent("Fake Motors", analysis, llm)
    assert answer["ok"] and answer["llm_calls"] == 2 and "opposite direction" in llm.prompts[1]


@pytest.mark.parametrize("words", ["The share is expensive.", "It has a very high price-to-book ratio."])
def test_opinion_about_the_price_is_rejected(words):
    analysis = get_analysis(make_fundamentals(make_years(100, 110, 120)))
    answer = run_fundamentals_agent("Fake Motors", analysis, FakeLLM(make_answer(words), make_answer(words)))
    assert "opinion about the price" in answer["error"]


@pytest.mark.parametrize("revenues, ok", [((100, 110, 120), True), ((100, 90, 120), False)])
def test_consistent_growth_needs_a_rise_every_year(revenues, ok):
    analysis = get_analysis(make_fundamentals(make_years(*revenues)))
    bad = make_answer("Revenue shows consistent growth.")
    assert run_fundamentals_agent("Fake Motors", analysis, FakeLLM(bad, bad))["ok"] is ok


def test_a_year_without_a_rise_must_be_mentioned():
    analysis = get_analysis(make_fundamentals(make_years(100, 90, 120)))
    assert "rose in 1 of the last 2 years, but not in the year to 2024-03-31" in describe_facts(analysis["data"])
    llm = FakeLLM(make_answer("Revenue rose overall."), make_answer("Revenue rose overall, but not in 2024."))
    answer = run_fundamentals_agent("Fake Motors", analysis, llm)
    assert answer["ok"] and "year to 2024-03-31 had no rise" in llm.prompts[1]


def test_failed_data_means_no_llm_call():
    llm = FakeLLM()
    assert run_fundamentals_agent("Fake Motors", {"ok": False, "error": "no data"}, llm)["ok"] is False
    assert llm.prompts == []


def test_a_slowdown_must_be_mentioned():
    analysis = get_analysis(make_fundamentals(make_years(100e9, 120e9, 124e9)))  # +20%, then +3.33%
    assert "Growth in the latest year was slower than the average over 2 years" in describe_facts(analysis["data"])
    llm = FakeLLM(make_answer("Revenue rose."), make_answer("Revenue rose, but slower than average."))
    answer = run_fundamentals_agent("Fake Motors", analysis, llm)
    assert answer["ok"] and answer["llm_calls"] == 2


def make_profits(*profits):
    """Revenue rises every year, so only the profit line can name a year without a rise."""
    years = make_years(*[100e9 * 1.1**year for year in range(len(profits))])
    return [{**year, "net_income": profit} for year, profit in zip(years, profits)]


@pytest.mark.parametrize("profits", [(9e9, 8e9, 7e9, -3e9), (-9e9, 5e9, -4e9), (9e9, -1e9), (-9e9, -5e9, 2e9), (5e9, 4e9, 6e9)])
def test_every_year_that_must_be_mentioned_is_in_the_facts(profits):
    data = get_analysis(make_fundamentals(make_profits(*profits)))["data"]
    assert all(day in describe_facts(data) for day in data["net_income"]["no_rise"])


def test_a_smaller_loss_is_not_called_a_rise_in_profit():
    text = describe(make_profits(-9e9, -5e9, -2e9))
    assert "-2.00 billion INR, which is a loss. The result was better than in the year before in 2 of the last 2 years" in text


def test_a_loss_must_be_mentioned():
    analysis = get_analysis(make_fundamentals(make_profits(-9e9, -2e9)))
    llm = FakeLLM(make_answer("Revenue rose."), make_answer("Revenue rose, but there was a loss."))
    answer = run_fundamentals_agent("Fake Motors", analysis, llm)
    assert answer["ok"] and "made a loss" in llm.prompts[1]


def test_a_small_debt_does_not_look_like_zero():
    assert "in the company: less than 0.01, which is small but not zero" in describe(debt_to_equity=0.0008)
    assert "in the company: 0.00" in describe(debt_to_equity=0)


@pytest.mark.parametrize("words, debt, ok", [
    ("It has zero debt.", 8e8, False), ("The company is debt-free.", 8e8, False), ("It has zero debt.", 0, True),
    ("There is no debt-to-equity ratio here.", 8e8, True), ("It has very little debt.", 8e8, True), ("It has almost no debt.", 8e8, True), ("It is virtually debt-free.", 8e8, True),
])
def test_no_debt_is_only_accepted_if_true(words, debt, ok):
    analysis = get_analysis(make_fundamentals(total_debt=debt))
    assert run_fundamentals_agent("Fake Motors", analysis, FakeLLM(make_answer(words), make_answer(words)))["ok"] is ok


@pytest.mark.parametrize("words, ok", [
    ("Its liabilities exceed its assets.", False), ("The company owes more than it owns.", False),
    ("It has many assets.", False), ("It owns less than the company owes.", False),
    ("Price-to-book compares the price with net assets, what the company owns minus what it owes.", True),
])
def test_claims_about_totals_that_we_never_gave_are_rejected(words, ok):
    analysis = get_analysis(make_fundamentals(debt_to_equity=0.84))
    llm = FakeLLM(make_answer(words), make_answer(words))
    assert run_fundamentals_agent("Fake Motors", analysis, llm)["ok"] is ok
    assert ok or "the facts do not give them" in llm.prompts[1]
