"""The one place that decides which LLM the agents use."""

import os
from pathlib import Path

import httpx
from crewai import LLM
from dotenv import load_dotenv
from google.genai.errors import ServerError

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
DEFAULT_MODEL = "gemini/gemini-3.1-flash-lite"
MAX_OUTPUT_TOKENS = 4000
# In 7 practice reports, all 44 answers came within 4.5 seconds and 5 calls got none. So do not wait long, ask again.
TIMEOUT_SECONDS = 15  # Google's minimum is 10
# Too slow, a broken connection, or a problem of the service (error 5xx). The same question can work a moment later.
TEMPORARY = (httpx.TransportError, ServerError)


class MissingKey(Exception):
    """No API key was found in .env."""


def _read_wait(body):
    """Gemini says how long to wait, such as "43s". None if it does not."""
    for detail in body.get("error", {}).get("details", []):
        if delay := detail.get("retryDelay"):
            return float(delay.removesuffix("s"))
    return None


def _make_hooks(on_request, on_answer):
    """Functions that the HTTP client runs for every real request and answer."""

    def before(request):
        if on_request:
            on_request()  # can raise LimitReached, then nothing is sent

    def after(response):
        is_busy = response.status_code == 429
        if on_answer and (response.is_success or is_busy):
            response.read()
            body = response.json()
            on_answer(body.get("usageMetadata", {}).get("totalTokenCount", 0), is_busy, _read_wait(body))

    return {"request": [before], "response": [after]}


def get_llm(on_request=None, on_answer=None):
    """on_request() runs before every real request, on_answer(tokens, is_busy, wait) after it. See agents/budget.py."""
    load_dotenv(ENV_FILE)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise MissingKey("GEMINI_API_KEY is empty. Copy .env.example to .env and add your key.")
    return LLM(
        model=os.getenv("LLM_MODEL") or DEFAULT_MODEL,
        api_key=key,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        client_params={"http_options": {
            "timeout": TIMEOUT_SECONDS * 1000,  # milliseconds
            "client_args": {"event_hooks": _make_hooks(on_request, on_answer)},
        }},
    )
