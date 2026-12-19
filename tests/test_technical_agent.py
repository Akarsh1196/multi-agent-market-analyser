import json

from agents.technical_agent import describe_facts, run_technical_agent
from analysis.technical import calculate_technical
from tests.fakes import FakeLLM
from tests.test_technical import make_rows


def make_result(days):
    data = {"currency": "INR", **calculate_technical(make_rows(range(1, days + 1)))}
    return {"ok": True, "error": None, "source": "Fake", "fetched_at": "now", "data": data}


def make_answer(overview):
    part = "This part has no figures."
    return json.dumps({"overview": overview, "trend": part, "momentum": part, "levels": part})


def test_figures_from_the_facts_are_accepted():
    llm = FakeLLM(make_answer("The price closed at 300 INR, above its 200-day average of 200.5."))
    assert run_technical_agent("Fake Motors", make_result(300), llm)["ok"]


def test_invented_figure_is_rejected_and_explained():
    llm = FakeLLM(make_answer("The price could reach 987 INR."), make_answer("The price has been rising."))
    answer = run_technical_agent("Fake Motors", make_result(300), llm)
    assert answer["ok"] and answer["llm_calls"] == 2
    assert "not in the facts" in llm.prompts[1] and "987" not in llm.prompts[1]


def test_missing_numbers_are_described_as_missing():
    text = describe_facts(make_result(30)["data"])
    assert "None" not in text and text.count("not enough data") == 9


def test_python_decides_above_and_below():
    text = describe_facts(make_result(300)["data"])
    assert "Price compared with it: 8.89% above" in text  # 300 compared with the 50-day average 275.5
    assert "This level compared with the price: 20.00% below" in text  # support 240 compared with 300
    assert "This level compared with the price: 0.33% above" in text  # resistance 301 compared with 300


def test_no_prices_means_no_llm_call():
    llm = FakeLLM()
    answer = run_technical_agent("Fake Motors", {"ok": False, "error": "not enough data: no prices"}, llm)
    assert answer["ok"] is False and llm.prompts == []


def test_turned_around_percentage_is_rejected():
    # The facts say support is 20.00% below the price, so the price is 25% above support, not 20%.
    llm = FakeLLM(make_answer("The price is 20% above support."), make_answer("Support is 20% below the price."))
    answer = run_technical_agent("Fake Motors", make_result(300), llm)
    assert answer["ok"] and answer["llm_calls"] == 2 and "turned around" in llm.prompts[1]
