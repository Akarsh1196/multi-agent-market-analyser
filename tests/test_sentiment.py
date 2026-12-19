import pytest

from analysis import sentiment
from tests.test_news_agent import make_news

GOOD = {"positive": 0.8, "negative": 0.1, "neutral": 0.1}
BAD = {"positive": 0.1, "negative": 0.8, "neutral": 0.1}
PLAIN = {"positive": 0.1, "negative": 0.1, "neutral": 0.8}


@pytest.mark.parametrize(
    "scores, average, overall",
    [
        ([GOOD, GOOD, PLAIN], 0.47, "positive"),  # (0.7 + 0.7 + 0) / 3
        ([BAD, BAD, PLAIN], -0.47, "negative"),
        ([GOOD, BAD, PLAIN], 0.0, "mixed"),
        ([PLAIN, PLAIN, PLAIN], 0.0, "neutral"),
        ([GOOD, GOOD], 0.7, None),  # too few headlines
    ],
)
def test_summary_matches_hand_calculations(scores, average, overall):
    summary = sentiment.summarize(scores)
    assert summary["average"] == average and summary["overall"] == overall


def test_each_headline_gets_its_own_label(monkeypatch):
    monkeypatch.setattr(sentiment, "score_texts", lambda texts: [GOOD, BAD, PLAIN])
    data = sentiment.get_sentiment(make_news("Up", "Down", "Meeting"))["data"]
    assert [(item["title"], item["label"]) for item in data["headlines"]] == [
        ("Up", "positive"), ("Down", "negative"), ("Meeting", "neutral")
    ]
    assert data["headlines"][0]["confidence"] == 0.8
    assert data["counts"] == {"positive": 1, "negative": 1, "neutral": 1}


def test_missing_model_is_a_clear_error(monkeypatch):
    def fail(texts):
        raise sentiment.ModelMissing("FinBERT is not downloaded")

    monkeypatch.setattr(sentiment, "score_texts", fail)
    answer = sentiment.get_sentiment(make_news("Up"))
    assert answer["ok"] is False and "not downloaded" in answer["error"]


def test_failed_news_is_passed_on():
    failed = {"ok": False, "error": "no internet"}
    assert sentiment.get_sentiment(failed) is failed
