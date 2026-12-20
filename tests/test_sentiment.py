import time
from concurrent.futures import ThreadPoolExecutor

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
    data = sentiment.get_sentiment(make_news("FAKE up", "FAKE down", "FAKE meets"), "FAKE.NS", "Fake Motors")["data"]
    assert [(item["title"], item["label"]) for item in data["headlines"]] == [
        ("FAKE up", "positive"), ("FAKE down", "negative"), ("FAKE meets", "neutral")
    ]
    assert data["headlines"][0]["confidence"] == 0.8
    assert data["counts"] == {"positive": 1, "negative": 1, "neutral": 1}


def test_missing_model_is_a_clear_error(monkeypatch):
    def fail(texts):
        raise sentiment.ModelMissing("FinBERT is not downloaded")

    monkeypatch.setattr(sentiment, "score_texts", fail)
    answer = sentiment.get_sentiment(make_news("FAKE up"), "FAKE.NS", "Fake Motors")
    assert answer["ok"] is False and "not downloaded" in answer["error"]


def test_failed_news_is_passed_on():
    failed = {"ok": False, "error": "no internet"}
    assert sentiment.get_sentiment(failed, "FAKE.NS", "Fake Motors") is failed


def test_titles_that_do_not_name_the_company_are_skipped(monkeypatch):
    monkeypatch.setattr(sentiment, "score_texts", lambda texts: [GOOD] * len(texts))
    news = make_news("FAKE wins a deal", "Other company grows")
    data = sentiment.get_sentiment(news, "FAKE.NS", "Fake Motors")["data"]
    assert [item["title"] for item in data["headlines"]] == ["FAKE wins a deal"] and data["skipped"] == 1
    short = make_news("Lender is lagging, says Fake report")
    assert sentiment.get_sentiment(short, "FMOT.NS", "Fake Motors")["ok"]  # first word of the name
    none_left = sentiment.get_sentiment(make_news("Other company grows"), "FAKE.NS", "Fake Motors")
    assert "not enough data" in none_left["error"]


def test_only_one_thread_loads_the_model(monkeypatch):
    loading, most = [], []

    def slow_load():
        loading.append(1)
        most.append(len(loading))
        time.sleep(0.01)
        loading.pop()
        return "tokenizer", "model"

    monkeypatch.setattr(sentiment, "_load_model", slow_load)
    with ThreadPoolExecutor(5) as pool:
        assert list(pool.map(lambda _: sentiment._get_model(), range(5))) == [("tokenizer", "model")] * 5
    assert max(most) == 1


@pytest.mark.parametrize("title, parts", [
    ("Profit up despite growing debt", ["Profit up", "growing debt"]),
    ("Fake wins deal even as margins shrink", ["Fake wins deal", "margins shrink"]),
    ("Sales offset weak exports, lifts shares", ["weak exports", "lifts shares"]),  # "Sales" is one word
    ("Assets and yet-to-open stores", ["Assets and yet-to-open stores"]),  # no join inside a word
])
def test_titles_are_split_where_the_statement_changes(title, parts):
    assert sentiment.split_title(title) == parts


def test_bad_half_is_found_without_changing_the_label_or_the_mood(monkeypatch):
    bad = {"growing debt", "Fake Motors margins shrink", "FAKE falls but debt grows", "debt grows"}
    monkeypatch.setattr(sentiment, "score_texts", lambda texts: [BAD if text in bad else GOOD for text in texts])
    news = make_news("FAKE up despite growing debt", "FAKE wins as margins shrink", "FAKE falls but debt grows", "FAKE up")
    data = sentiment.get_sentiment(news, "FAKE.NS", "Fake Motors")["data"]
    assert [(item["label"], item["bad_parts"]) for item in data["headlines"]] == [
        ("positive", ["growing debt"]),
        ("positive", ["margins shrink"]),  # only negative together with the company name
        ("negative", []),  # the label already shows it
        ("positive", []),
    ]
    assert data["counts"] == {"positive": 3, "negative": 1, "neutral": 0} and data["average"] == 0.35
