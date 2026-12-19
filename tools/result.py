"""The one answer shape every data tool returns, plus safe fetching.

Good answer: {"data": {...}, "source": "...", "fetched_at": "...", "ok": True,  "error": None}
Bad answer:  {"data": None,  "source": "...", "fetched_at": "...", "ok": False, "error": "why"}
"""

import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from yfinance.exceptions import YFPricesMissingError, YFRateLimitError

MAX_TRIES = 3
TIMEOUT_SECONDS = 20
WAIT_SECONDS = 1


class NotEnoughData(Exception):
    """The source answered, but it does not have what we need. Trying again will not help."""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_ok(data, source):
    return {"data": data, "source": source, "fetched_at": _now(), "ok": True, "error": None}


def make_error(error, source):
    return {"data": None, "source": source, "fetched_at": _now(), "ok": False, "error": error}


def clean_number(value):
    """Return a normal number, or None if it is missing, text, NaN or infinite."""
    if isinstance(value, (bool, str)) or value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _run_with_timeout(func, *args):
    """Run func, but stop waiting after TIMEOUT_SECONDS."""
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(func, *args).result(timeout=TIMEOUT_SECONDS)
    finally:
        pool.shutdown(wait=False)


def safe_fetch(source, func, *args):
    """Call func(*args), retrying temporary problems. Always returns a result, never crashes."""
    for attempt in range(1, MAX_TRIES + 1):
        try:
            return make_ok(_run_with_timeout(func, *args), source)
        except NotEnoughData as error:
            return make_error(f"not enough data: {error}", source)
        except YFPricesMissingError:
            return make_error("not enough data: no prices found", source)
        except YFRateLimitError:
            # Asking again straight away would only make the block longer.
            return make_error("rate limit reached, try again later", source)
        except Exception as error:
            # Only the error type is shown: full messages can contain internal URLs.
            problem = type(error).__name__
        if attempt < MAX_TRIES:
            time.sleep(WAIT_SECONDS * attempt)
    return make_error(f"could not fetch after {MAX_TRIES} tries ({problem})", source)
