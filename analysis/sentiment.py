"""Score headlines with FinBERT, an AI model that runs on this computer. The overall score is plain maths.

FinBERT (ProsusAI/finbert) judges if the wording sounds positive, negative or neutral.
It does not know if the news is really good or bad for the share, and it makes mistakes.
"""

from functools import lru_cache
from threading import Lock

from tools.news import title_names_company
from tools.result import make_error

MODEL = "ProsusAI/finbert"
REVISION = "0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031"  # one exact version, so the scores cannot change by surprise
LABELS = ("positive", "negative", "neutral")
MIN_HEADLINES = 3  # fewer than this says too little about the overall mood
CLEAR_SCORE = 0.2  # our own simple limit, not tuned on data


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
    try:
        scores = score_texts([item["title"] for item in headlines])
    except ModelMissing as error:
        return make_error(str(error), MODEL)
    summary = summarize(scores)
    scored = [
        {**item, "label": label, "confidence": round(score[label], 2)}
        for item, label, score in zip(headlines, summary.pop("labels"), scores)
    ]
    return {**news, "data": {"model": MODEL, "headlines": scored, "skipped": skipped, **summary}}
