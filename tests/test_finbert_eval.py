import csv
import zipfile

import pytest

from evaluation import finbert


def test_broken_characters_are_repaired():
    broken = "Sale for £90m".encode().decode("latin-1").encode().decode("latin-1")
    assert broken != "Sale for £90m" and finbert.repair(broken) == "Sale for £90m"
    assert finbert.repair("Nestlé gains 5%") == "Nestlé gains 5%"


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(finbert, "DATA_FOLDER", tmp_path)
    (tmp_path / "fiqa").mkdir()
    (tmp_path / "phrasebank").mkdir()
    rows = {
        "train": [("Shop A and B sales fall", "A", -0.2, "headline"), ("Shop A and B sales fall", "B", -0.6, "headline"),
                  ("$A to the moon", "A", 0.9, "post")],
        "validation": [("Shop A and B sales fall", "A", -0.2, "headline")],  # the same row again
        "test": [("Bank profit rises 5 percent in first quarter", "Bank", 0.7, "headline")],
    }
    for name, content in rows.items():
        with open(tmp_path / "fiqa" / f"{name}.csv", "w", newline="") as file:
            writer = csv.writer(file)
            writer.writerows([("sentence", "target", "sentiment_score", "format"), *content])
    with zipfile.ZipFile(tmp_path / "phrasebank" / "FinancialPhraseBank-v1.0.zip", "w") as archive:
        text = "Bank profit rises 5 percent in the first quarter .@positive\nMail us at a@b.com now@neutral\n"
        archive.writestr("FinancialPhraseBank-v1.0/Sentences_50Agree.txt", text.encode("latin-1"))


def test_headlines_count_once_and_tweets_are_left_out(data):
    headlines = finbert.load_headlines()
    assert list(headlines) == ["Shop A and B sales fall", "Bank profit rises 5 percent in first quarter"]
    assert headlines["Shop A and B sales fall"] == pytest.approx(-0.4)


def test_training_sentences_are_found(data):
    training = finbert.load_training_sentences()
    assert training[1] == "Mail us at a@b.com now"
    assert list(finbert.find_known(finbert.load_headlines(), training)) == ["Bank profit rises 5 percent in first quarter"]


def test_numbers_match_hand_calculations():
    assert [finbert.to_label(score) for score in (0.11, 0.1, -0.1, -0.11)] == ["positive", "neutral", "neutral", "negative"]
    people = ["positive", "positive", "positive", "negative", "neutral"]
    model = ["positive", "positive", "negative", "negative", "positive"]
    result = finbert.measure(people, model)
    assert result["right"] == 3 and result["accuracy"] == 0.6 and result["always_most_common"] == 0.6
    assert result["opposite"] == 1
    assert result["average_f1"] == 0.444  # (2*2/6 + 2*1/3 + 0) / 3
    assert finbert.likely_range(8, 10) == [0.49, 0.943]  # known example of the Wilson interval
