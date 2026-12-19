import json

from agents.risk_agent import describe_facts, run_risk_agent
from analysis.risk import get_risk
from tests.fakes import FakeLLM
from tests.test_risk import WAVE, make_closes, make_prices

PRICES = make_prices(make_closes(WAVE))
MARKET = make_prices(make_closes([-change / 2 for change in WAVE]))


def make_answer(overview):
    part = "This part has no figures."
    return json.dumps({"overview": overview, "volatility": part, "drawdown": part, "beta": part})


def test_facts_explain_beta_and_its_direction():
    text = describe_facts(get_risk(PRICES, MARKET, "Fake Index")["data"])
    assert "Beta against Fake Index: -2.00." in text
    assert "when Fake Index moved 1%, the stock moved 2.00% in the opposite direction" in text
    assert "That is 100% more movement than Fake Index" in text


def test_missing_market_is_described_as_missing():
    text = describe_facts(get_risk(PRICES, None, None)["data"])
    assert text.count("not enough data") == 4 and "None" not in text


def test_price_that_never_fell_has_no_drawdown_text():
    rising = make_prices(make_closes([0.01] * 100))
    assert "none, the closing price never fell" in describe_facts(get_risk(rising, None, None)["data"])


def test_invented_figure_is_rejected():
    risk = get_risk(PRICES, MARKET, "Fake Index")
    bad = make_answer("It could fall 77% next year.")
    assert "not in the facts" in run_risk_agent("Fake Motors", risk, FakeLLM(bad, bad))["error"]
    assert run_risk_agent("Fake Motors", risk, FakeLLM(make_answer("It moved more than the index.")))["ok"]


def test_no_prices_means_no_llm_call():
    llm = FakeLLM()
    assert run_risk_agent("Fake Motors", {"ok": False, "error": "no prices"}, llm)["ok"] is False
    assert llm.prompts == []
