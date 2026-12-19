"""The one place that decides which LLM the agents use."""

import os
from pathlib import Path

from crewai import LLM
from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
DEFAULT_MODEL = "gemini/gemini-3.1-flash-lite"
MAX_OUTPUT_TOKENS = 4000
TIMEOUT_SECONDS = 30


class MissingKey(Exception):
    """No API key was found in .env."""


def get_llm():
    load_dotenv(ENV_FILE)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise MissingKey("GEMINI_API_KEY is empty. Copy .env.example to .env and add your key.")
    return LLM(
        model=os.getenv("LLM_MODEL") or DEFAULT_MODEL,
        api_key=key,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        client_params={"http_options": {"timeout": TIMEOUT_SECONDS * 1000}},  # milliseconds
    )
