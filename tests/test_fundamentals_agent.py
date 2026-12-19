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
    assert "Over 2 years it was on average 10.00% higher than the previous year" in text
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


def test_failed_data_means_no_llm_call():
    llm = FakeLLM()
    assert run_fundamentals_agent("Fake Motors", {"ok": False, "error": "no data"}, llm)["ok"] is False
    assert llm.prompts == []
