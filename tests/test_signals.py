import pytest

from analysis.signals import compare_signals, describe_signals, find_signals

FAILED = {"ok": False}


def make_data(trend="up", growth=(5, 5, 5, 5), mood="positive", headlines=10, pace=None, profit_made=100, made_loss=False):
    quarter_revenue, quarter_eps, revenue, profit = growth
    return {
        "technical": {"ok": True, "data": {"trend": trend}},
        "fundamentals": {"ok": True, "data": {
            "quarter_revenue_growth": quarter_revenue, "quarter_eps_growth": quarter_eps,
            "revenue": {"one_year": revenue, "pace": None}, "net_income": {"one_year": profit, "pace": pace, "latest": profit_made},
            "made_loss": made_loss,
        }},
        "sentiment": {"ok": True, "data": {"overall": mood, "headlines": [{"date": None}] * headlines}},
    }


@pytest.mark.parametrize(
    "growth, direction",
    [((5, 5, 5, 5), "positive"), ((-5, -5, -5, 0), "negative"), ((5, 5, 5, -5), "mixed"),
     ((None, 5, None, 5), "positive"), ((None,) * 4, None)],
)
def test_growth_direction(growth, direction):
    assert find_signals(make_data(growth=growth))[1]["direction"] == direction


@pytest.mark.parametrize("growth, direction", [((5, 5, 5, None), "mixed"), ((-5, None, -5, None), "negative"), ((None,) * 4, "negative")])
def test_a_loss_is_never_positive_growth(growth, direction):
    signal = find_signals(make_data(growth=growth, profit_made=-100))[1]
    assert signal["direction"] == direction and "a loss" in signal["detail"].partition("last full year: ")[2]
    recent = find_signals(make_data(growth=growth, profit_made=None, made_loss=True))[1]
    assert recent["direction"] == direction and "last 12 months: a loss" in recent["detail"]


def test_every_growth_figure_is_named():
    detail = find_signals(make_data(growth=(5, -5, 5, None), profit_made=-100))[1]["detail"]
    assert detail == "latest quarter: revenue rose, profit per share did not rise; last full year: revenue rose, a loss instead of a profit"
    assert find_signals(make_data(growth=(None,) * 4))[1]["detail"] == "no growth figures"


def test_slower_growth_is_shown_but_stays_positive():
    growth = find_signals(make_data(pace="slower"))[1]
    assert growth["direction"] == "positive" and "yearly rise in profit was slower than average" in growth["detail"]
    assert "slower" not in find_signals(make_data(pace="faster"))[1]["detail"]


def test_everything_positive_is_one_agreement():
    result = compare_signals(find_signals(make_data()))
    assert result["agree"] == {"positive": ["price trend", "business growth", "headline mood"]}
    assert result["disagree"] == {} and result["unclear"] == []


def test_opposite_directions_are_a_disagreement():
    lines = describe_signals(find_signals(make_data(trend="down")))
    assert "They agree: positive (business growth, headline mood)" in lines
    assert "They disagree: positive (business growth, headline mood) but negative (price trend)" in lines


def test_mixed_and_missing_areas_are_never_an_agreement():
    data = {**make_data(trend="mixed", mood="neutral"), "fundamentals": FAILED}
    result = compare_signals(find_signals(data))
    assert result == {
        "agree": {}, "disagree": {}, "unclear": ["price trend", "headline mood"], "missing": ["business growth"]
    }


@pytest.mark.parametrize("days, headlines, weak", [(2, 10, False), (40, 10, True), (2, 5, True), (None, 10, True)])
def test_old_or_few_headlines_are_weak_evidence(monkeypatch, days, headlines, weak):
    monkeypatch.setattr("analysis.signals.newest_age_days", lambda items: days)
    assert find_signals(make_data(headlines=headlines))[2]["weak"] is weak


def test_failed_data_gives_no_directions():
    signals = find_signals({"technical": FAILED, "fundamentals": FAILED, "sentiment": FAILED})
    assert [signal["direction"] for signal in signals] == [None, None, None]
    assert "They agree: no areas with the same clear direction" in describe_signals(signals)
