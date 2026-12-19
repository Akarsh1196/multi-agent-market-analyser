"""Download FinBERT once (about 440 MB), then check it on three easy sentences.

Run:  .venv/bin/python -m scripts.download_finbert

FinBERT by Prosus AI, licence CC BY-NC-SA 4.0 (non-commercial): https://huggingface.co/ProsusAI/finbert
"""

import os

os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"  # must be set before the import below

from huggingface_hub import snapshot_download

from analysis.sentiment import MODEL, REVISION, score_texts

FILES = ["config.json", "model.safetensors", "vocab.txt", "tokenizer_config.json", "special_tokens_map.json"]
EXAMPLES = {
    "Profit rose sharply and the company raised its forecast.": "positive",
    "Profit fell sharply and the company cut jobs.": "negative",
    "The company will hold its annual meeting on Monday.": "neutral",
}


def main():
    print("Saved in:", snapshot_download(MODEL, revision=REVISION, allow_patterns=FILES))
    for (text, expected), score in zip(EXAMPLES.items(), score_texts(list(EXAMPLES))):
        label = max(score, key=score.get)
        print(f"[{'OK' if label == expected else 'WRONG'}] {label} {score[label]:.2f}  {text}")


if __name__ == "__main__":
    main()
