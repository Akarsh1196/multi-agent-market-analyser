"""Every result says when, with which code and with which models it was made."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
RESULTS = FOLDER / "results"
REPORTS_FOLDER = FOLDER.parent / ".cache" / "eval" / "reports"  # full texts, to read by hand. Never in git


def _git(*args):
    return subprocess.run(["git", *args], cwd=FOLDER, capture_output=True, text=True, check=True).stdout.strip()


def make_stamp(**models):
    return {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _git("rev-parse", "--short", "HEAD"),
        # True means the result cannot be repeated from the commit alone. Old results do not count.
        "uncommitted_changes": bool(_git("status", "--porcelain", "--", ".", "..", ":!results")),
        **models,
    }


def save(name, result):
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return path
