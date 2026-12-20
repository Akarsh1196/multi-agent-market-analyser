"""Download the two public datasets for the FinBERT test (about 0.9 MB), in one exact version each.

Run:  .venv/bin/python -m scripts.download_eval_data

- FiQA 2018 Task 1 (Maia et al.), copy by pauri32 on Hugging Face. No licence is stated, so the texts stay in
  .cache and must never be committed or shown. We only publish our own numbers.
- Financial PhraseBank (Malo et al. 2014), licence CC BY-NC-SA 3.0. FinBERT was trained on it, so it is only
  used to find sentences that FinBERT already knows.
"""

import hashlib

import httpx

from evaluation.finbert import DATA_FOLDER

SITE = "https://huggingface.co/datasets"
FIQA = f"{SITE}/pauri32/fiqa-2018/resolve/74b7dd5d4fc61e0fa5d979bef2c53111ea69c58a"
PHRASEBANK = f"{SITE}/takala/financial_phrasebank/resolve/8d3fe0c36d5feec6b3cc5e455b0fcb4820fb9964/data"
FILES = {  # where to save it: (where it comes from, its SHA-256 fingerprint)
    "fiqa/train.csv": (f"{FIQA}/train.csv", "8789e9d4962916aa434e5842866d836e337dd5fd0e879fd25f9f7640fb87d8c2"),
    "fiqa/validation.csv": (f"{FIQA}/validation.csv", "87fe6cf8c0cfacaf3cd82fdf729ef5283284995f8831e7919eb947db233f8f24"),
    "fiqa/test.csv": (f"{FIQA}/test.csv", "751d420cec6baee971675d8b70fe4b99e780e3f6e2e21416b3d676895ab506c5"),
    "phrasebank/FinancialPhraseBank-v1.0.zip": (
        f"{PHRASEBANK}/FinancialPhraseBank-v1.0.zip", "0e1a06c4900fdae46091d031068601e3773ba067c7cecb5b0da1dcba5ce989a6"
    ),
}


def is_right(content, fingerprint):
    return hashlib.sha256(content).hexdigest() == fingerprint


def main():
    for name, (url, fingerprint) in FILES.items():
        path = DATA_FOLDER / name
        if path.exists() and is_right(path.read_bytes(), fingerprint):
            print(f"[OK] {name} is already here")
            continue
        content = httpx.get(url, follow_redirects=True, timeout=60).raise_for_status().content
        if not is_right(content, fingerprint):
            raise SystemExit(f"[FAILED] {name} is not the expected file, nothing was saved")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        print(f"[OK] {name} downloaded")


if __name__ == "__main__":
    main()
