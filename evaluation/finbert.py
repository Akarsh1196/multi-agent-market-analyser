"""How often does FinBERT agree with people about the mood of a headline?

People scored the FiQA 2018 headlines from -1 to 1. These rules were fixed before the first run:
- headlines only, because the app does not score tweets
- every headline counts once. If it has several scores (one per company), we use their average
- above 0.1 is positive, below -0.1 is negative, in between is neutral. This is the rule of the dataset's copy
- headlines that also appear in FinBERT's training data (Financial PhraseBank) are removed

Only numbers are saved, never the texts, because FiQA states no licence.

Run:  .venv/bin/python -m evaluation.finbert
"""

import argparse
import csv
import io
import math
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from analysis.sentiment import LABELS, MODEL, REVISION, score_texts
from evaluation.stamp import make_stamp, save
from tools.text import clean_text

DATA_FOLDER = Path(__file__).resolve().parent.parent / ".cache" / "eval"
CUT_OFF = 0.1
OTHER_CUT_OFFS = (0.05, 0.2)  # to see how much the result depends on our choice
SAME_WORDS = 0.8  # two texts count as the same if they share at least 80% of their words
BATCH = 32


def repair(text):
    """Some characters were saved in the wrong form, twice: "£" became "Ã\x82Â£"."""
    for _ in range(3):
        try:
            text = text.encode("latin-1").decode("utf-8")
        except UnicodeError:
            break
    return clean_text(text, max_length=500)


def words(text):
    return frozenset(re.findall(r"[a-z0-9]+", text.lower()))


def load_headlines():
    """Returns {headline: average score}."""
    scores = defaultdict(dict)
    titles = {}
    for name in ("train", "validation", "test"):
        with open(DATA_FOLDER / "fiqa" / f"{name}.csv", encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                if row["format"] == "headline":
                    title = repair(row["sentence"])
                    key = " ".join(re.findall(r"[a-z0-9]+", title.lower()))
                    titles.setdefault(key, title)
                    scores[key][row["target"]] = float(row["sentiment_score"])  # repeated rows count once
    return {titles[key]: sum(found.values()) / len(found) for key, found in scores.items()}


def load_training_sentences():
    with zipfile.ZipFile(DATA_FOLDER / "phrasebank" / "FinancialPhraseBank-v1.0.zip") as archive:
        with archive.open("FinancialPhraseBank-v1.0/Sentences_50Agree.txt") as file:
            lines = io.TextIOWrapper(file, encoding="latin-1").read().splitlines()
    return [line.rpartition("@")[0] for line in lines if "@" in line]


def find_known(headlines, training):
    """Headlines that share most of their words with a training sentence: {headline: that sentence}."""
    known_words = [(words(sentence), sentence) for sentence in training]
    found = {}
    for headline in headlines:
        mine = words(headline)
        for other, sentence in known_words:
            if mine and len(mine & other) >= SAME_WORDS * len(mine | other):
                found[headline] = sentence
                break
    return found


def to_label(score, cut_off=CUT_OFF):
    return "positive" if score > cut_off else "negative" if score < -cut_off else "neutral"


def likely_range(right, total):
    """The 95% Wilson interval: with a small sample, the true accuracy can be anywhere in this range."""
    z, share = 1.96, right / total
    middle = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z / (1 + z * z / total) * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    return [round(middle - half, 3), round(middle + half, 3)]


def measure(people, model):
    """Both are lists of labels in the same order."""
    pairs = Counter(zip(people, model))
    total, right = len(people), sum(pairs[label, label] for label in LABELS)
    per_label, f1 = {}, []
    for label in LABELS:
        by_people = sum(pairs[label, other] for other in LABELS)
        by_model = sum(pairs[other, label] for other in LABELS)
        hits = pairs[label, label]
        per_label[label] = {"by_people": by_people, "by_model": by_model, "both": hits}
        f1.append(2 * hits / (by_people + by_model) if by_people + by_model else 0)
    return {
        "headlines": total,
        "right": right,
        "accuracy": round(right / total, 3),
        "likely_range": likely_range(right, total),
        # Always giving the most common label needs no model at all, so FinBERT must beat this.
        "always_most_common": round(max(Counter(people).values()) / total, 3),
        "average_f1": round(sum(f1) / len(f1), 3),
        "opposite": pairs["positive", "negative"] + pairs["negative", "positive"],
        "per_label": per_label,
        "people_to_model": {mine: {other: pairs[mine, other] for other in LABELS} for mine in LABELS},
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--show", type=int, default=0, help="print this many of the worst mistakes, never saved")
    options = parser.parse_args(argv)
    try:
        headlines, training = load_headlines(), load_training_sentences()
    except FileNotFoundError:
        sys.exit("[FAILED] the datasets are missing, run: python -m scripts.download_eval_data")
    known = find_known(headlines, training)
    tested = {title: score for title, score in headlines.items() if title not in known}
    titles = list(tested)
    answers = [score for start in range(0, len(titles), BATCH) for score in score_texts(titles[start:start + BATCH])]
    model = [max(LABELS, key=answer.get) for answer in answers]
    result = measure([to_label(score) for score in tested.values()], model)
    others = {str(cut_off): measure([to_label(score, cut_off) for score in tested.values()], model)["accuracy"]
              for cut_off in OTHER_CUT_OFFS}
    stamp = make_stamp(finbert=MODEL, finbert_revision=REVISION)
    path = save("finbert", {
        **stamp, "dataset": "FiQA 2018 Task 1, headlines only", "unique_headlines": len(headlines),
        "removed_as_known": len(known), "cut_off": CUT_OFF, **result, "accuracy_with_other_cut_offs": others,
    })
    low, high = result["likely_range"]
    print(f"FinBERT on {result['headlines']} FiQA headlines ({len(known)} of {len(headlines)} removed: in its training data)")
    print(f"  same label as people     {result['right']} of {result['headlines']} = {result['accuracy']:.1%}, "
          f"likely between {low:.1%} and {high:.1%}")
    print(f"  always most common label {result['always_most_common']:.1%}")
    print(f"  average F1               {result['average_f1']:.3f}")
    print(f"  opposite label           {result['opposite']}")
    for label, numbers in result["per_label"].items():
        print(f"  {label:9} people: {numbers['by_people']:3}  FinBERT: {numbers['by_model']:3}  both: {numbers['both']:3}")
    print(f"  accuracy with other cut-offs: {others}")
    print(f"Saved to {path.name}, commit {stamp['commit']}")
    worst = sorted(zip(titles, tested.values(), model, answers), key=lambda item: -abs(
        item[1] - (item[3]["positive"] - item[3]["negative"])))
    for title, score, label, answer in worst[:options.show]:
        print(f"  people {score:+.2f}, FinBERT {label} {answer[label]:.2f}: {title}")


if __name__ == "__main__":
    main()
