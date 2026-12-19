"""Save answers to disk for a while, so we do not ask the same website again and again."""

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from tools.result import safe_fetch

CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache"


def _path(key):
    # quote() turns risky characters like "/" into safe ones, so a key cannot leave CACHE_DIR.
    return CACHE_DIR / f"{quote(key, safe='')}.json"


def read_cache(key, max_age_seconds):
    """Return the saved answer, or None if there is none, it is too old, or it is damaged."""
    try:
        answer = json.loads(_path(key).read_text(encoding="utf-8"))
        age = datetime.now(timezone.utc) - datetime.fromisoformat(answer["fetched_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return answer if 0 <= age.total_seconds() < max_age_seconds else None


def write_cache(key, answer):
    """Save the answer. If the disk is full or read-only we simply go on without a cache."""
    text = json.dumps(answer, allow_nan=False)
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        # Write to a temporary file, then rename: nobody can ever read a half-written file.
        with tempfile.NamedTemporaryFile("w", dir=CACHE_DIR, delete=False, encoding="utf-8") as file:
            file.write(text)
        os.replace(file.name, _path(key))
    except OSError:
        pass


def cached_fetch(key, max_age_seconds, source, func, *args):
    """Use the saved answer if it is fresh, otherwise fetch. Only good answers are saved."""
    saved = read_cache(key, max_age_seconds)
    if saved:
        return saved
    answer = safe_fetch(source, func, *args)
    if answer["ok"]:
        write_cache(key, answer)
    return answer
