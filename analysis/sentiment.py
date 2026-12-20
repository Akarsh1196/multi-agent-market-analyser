"""Score headlines with FinBERT, an AI model that runs on this computer. The overall score is plain maths.

FinBERT (ProsusAI/finbert) judges if the wording sounds positive, negative or neutral.
It does not know if the news is really good or bad for the share, and it makes mistakes.
"""

import re
from functools import lru_cache
from threading import Lock

from tools.news import short_name, title_names_company
from tools.result import make_error

MODEL = "ProsusAI/finbert"
REVISION = "0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031"  # one exact version, so the scores cannot change by surprise
LABELS = ("positive", "negative", "neutral")
MIN_HEADLINES = 3  # fewer than this says too little about the overall mood
CLEAR_SCORE = 0.2  # our own simple limit, not tuned on data

# Places where a headline often changes from one statement to another, such as "despite" or a comma.
JOINS = re.compile(
    r"\s*[,;:]\s+|\s+[-–—]\s+|\s+(?:(?:even )?(?:as|though)|although|despite|while|whereas|but|yet|however|amid"
    r"|offsets?|outweighs?)\s+", re.IGNORECASE)

_LOADING = Lock()


class ModelMissing(Exception):
    """FinBERT has not been downloaded yet."""


@lru_cache(maxsize=1)
def _load_model():
    # Imported here because these libraries are slow to load and only this agent needs them.
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from transformers.utils import logging

    logging.disable_progress_bar()
    options = {"revision": REVISION, "local_files_only": True}  # never goes to the internet
    try:
        tokenizer = AutoTokenizer.from_pretrained(MODEL, **options)
        # safetensors files hold only numbers, so unlike older formats they cannot run hidden code.
        model = AutoModelForSequenceClassification.from_pretrained(MODEL, use_safetensors=True, **options)
    except OSError as error:
        raise ModelMissing("FinBERT is not downloaded, run: python -m scripts.download_finbert") from error
    return tokenizer, model.eval()


def _get_model():
    """Only one thread may load the model. Loading it twice at the same time crashes."""
    with _LOADING:
        return _load_model()


def score_texts(texts):
    """Return one dict per text, such as {"positive": 0.9, "negative": 0.03, "neutral": 0.07}."""
    tokenizer, model = _get_model()
    import torch

    inputs = tokenizer(texts, padding=True, truncation=True, return_tensors="pt")
    with torch.inference_mode():
        rows = torch.softmax(model(**inputs).logits, dim=-1).tolist()
    names = model.config.id2label
    return [{names[i]: value for i, value in enumerate(row)} for row in rows]


def summarize(scores):
    """Count the labels and average (positive - negative), from -1 to 1."""
    labels = [max(LABELS, key=score.get) for score in scores]
    counts = {label: labels.count(label) for label in LABELS}
    average = sum(score["positive"] - score["negative"] for score in scores) / len(scores)
    if len(scores) < MIN_HEADLINES:
        overall = None
    elif average > CLEAR_SCORE:
        overall = "positive"
    elif average < -CLEAR_SCORE:
        overall = "negative"
    else:
        overall = "mixed" if counts["positive"] and counts["negative"] else "neutral"
    return {"labels": labels, "counts": counts, "average": round(average, 2), "overall": overall}


def split_title(title):
    """"Profit up despite growing debt" becomes ["Profit up", "growing debt"]. One-word pieces are dropped."""
    return [part for part in JOINS.split(title) if len(part.split()) > 1]


def find_bad_parts(titles, ticker, name):
    """For each title, the pieces that FinBERT calls negative when it reads them without the rest.

    One label for a whole headline can hide its bad half. Each piece is scored alone and with the company
    name in front, because short pieces such as "profit margins shrink" are hard to judge.
    """
    texts = []
    for number, title in enumerate(titles):
        parts = split_title(title)
        for part in parts if len(parts) > 1 else []:
            texts.append((number, part, part))
            if not title_names_company(part, ticker, name):
                texts.append((number, part, f"{short_name(name)} {part}"))
    found = [[] for _ in titles]
    scores = score_texts([text for _, _, text in texts]) if texts else []
    for (number, part, _), score in zip(texts, scores):
        if max(LABELS, key=score.get) == "negative" and part not in found[number]:
            found[number].append(part)
    return found


def get_sentiment(news, ticker, name):
    """news is the result of tools.news.get_news().

    Only titles are scored, so titles that do not name the company are skipped.
    """
    if not news["ok"]:
        return news
    headlines = [item for item in news["data"]["headlines"] if title_names_company(item["title"], ticker, name)]
    if not headlines:
        return make_error("not enough data: no headline title names this company", news["source"])
    skipped = len(news["data"]["headlines"]) - len(headlines)
    titles = [item["title"] for item in headlines]
    try:
        scores = score_texts(titles)
        bad_parts = find_bad_parts(titles, ticker, name)
    except ModelMissing as error:
        return make_error(str(error), MODEL)
    summary = summarize(scores)
    scored = [
        {
            **item, "label": label, "confidence": round(score[label], 2),
            "bad_parts": [] if label == "negative" else bad,  # a negative label already shows the bad news
        }
        for item, label, score, bad in zip(headlines, summary.pop("labels"), scores, bad_parts)
    ]
    return {**news, "data": {"model": MODEL, "headlines": scored, "skipped": skipped, **summary}}
