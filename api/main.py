"""The web API. The website talks to this, never to Yahoo or the LLM directly.

Run:  make api    then open http://127.0.0.1:8000/docs
"""

import os
import re

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from tools.ticker import validate_ticker

DEFAULT_ORIGIN = "http://localhost:3000"  # the website while we build it
ORIGIN_PATTERN = re.compile(r"https?://[A-Za-z0-9.-]+(:\d+)?")


class Stock(BaseModel):
    ticker: str
    name: str
    exchange: str | None
    currency: str | None
    source: str
    fetched_at: str


def read_origins(text):
    """The websites whose pages may use this API in a browser, separated by commas."""
    origins = [origin.strip().rstrip("/") for origin in (text or DEFAULT_ORIGIN).split(",")]
    for origin in origins:
        if not ORIGIN_PATTERN.fullmatch(origin):  # also refuses "*", which would let every website in
            raise ValueError("FRONTEND_ORIGIN must look like https://example.com, with commas between several")
    return origins


def find_stock(text):
    """The checked stock, or an HTTP error that says whose problem it is."""
    answer = validate_ticker(text)
    if answer["ok"]:
        return {**answer["data"], "source": answer["source"], "fetched_at": answer["fetched_at"]}
    if answer["error"].startswith("invalid ticker"):
        status = 400  # what the user typed cannot be a ticker
    elif answer["error"].startswith("not enough data"):
        status = 404  # Yahoo does not know it, or it is not a company
    else:
        status = 503  # Yahoo cannot be reached now. The ticker may be fine
    raise HTTPException(status, answer["error"])


def create_app(origins):
    app = FastAPI(title="Market Analyst API", description="For research and learning only, not financial advice.")
    # This stops other websites in a browser. It does not stop scripts, so the request limits are still needed.
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    # A normal function, not "async": FastAPI then runs it in a thread, so a slow Yahoo does not block other users.
    @app.get("/api/stocks/{ticker}")
    def stock(ticker: str) -> Stock:
        return find_stock(ticker)

    return app


load_dotenv()
app = create_app(read_origins(os.getenv("FRONTEND_ORIGIN")))
