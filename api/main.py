"""The web API. The website talks to this, never to Yahoo or the LLM directly.

Run:  make api    then open http://127.0.0.1:8000/docs
"""

import asyncio
import os
import re
import sqlite3
from collections.abc import AsyncIterable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Callable

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

from analysis.compare import compare
from analysis.fundamentals import get_analysis
from analysis.periods import day_change, find_periods
from analysis.technical import LONG_DAYS, SHORT_DAYS, average_line
from api.jobs import Job, Jobs
from api.limits import REQUESTS_PER_MINUTE, ReportLimits, SmallBodies, TooMany, Window, describe_wait, name_user
from api.memory import Memory
from api.replay import Replay
from demo import source as demo
from tools.fundamentals import get_fundamentals
from tools.prices import get_prices
from tools.search import search_stocks
from tools.ticker import TICKER_PATTERN, validate_ticker

DEFAULT_ORIGIN = "http://localhost:3000"  # the website while we build it
LOOK_SECONDS = 0.1  # how often a listener looks for new messages
ORIGIN_PATTERN = re.compile(r"https?://[A-Za-z0-9.-]+(:\d+)?")


@dataclass
class Source:
    """Where the data comes from: Yahoo, or the files with the made-up companies of the public demo."""

    validate_ticker: Callable
    search_stocks: Callable
    get_prices: Callable
    get_fundamentals: Callable


# The functions are looked up at every call, so that a test can replace them.
YAHOO = Source(lambda text: validate_ticker(text), lambda text: search_stocks(text),
               lambda ticker: get_prices(ticker), lambda ticker: get_fundamentals(ticker))
DEMO = Source(demo.validate_ticker, demo.search_stocks, demo.get_prices, demo.get_fundamentals)


class Stock(BaseModel):
    ticker: str
    name: str
    exchange: str | None
    currency: str | None
    source: str
    fetched_at: str


class Candle(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float | None


class Point(BaseModel):
    date: str
    value: float


class Period(BaseModel):
    months: int | None  # None: all prices
    first_date: str
    change: float  # the last closing price against the first one. All prices here are closing prices
    percent: float | None
    high: float
    low: float
    average: float
    volume_high: float | None  # without the last day, when the market may still be open
    volume_average: float | None


class PriceHistory(BaseModel):
    ticker: str
    currency: str | None
    adjusted: bool  # old prices are corrected for splits and dividends
    rows: list[Candle]  # about two years, the oldest first
    average_50: list[Point]  # empty if the stock is too young
    average_200: list[Point]
    periods: list[Period]  # the shortest first. A young stock has fewer
    day_change: float | None  # since the trading day before
    day_percent: float | None
    source: str
    fetched_at: str


class Match(BaseModel):
    ticker: str
    name: str
    exchange: str


class Matches(BaseModel):
    matches: list[Match]  # at most six, the best first
    is_guess: bool  # True if none of them has the typed words, so the website asks "Did you mean"
    source: str
    fetched_at: str


class View(BaseModel):
    day: str  # when the report was written (UTC)
    trend: str | None  # positive, negative, mixed, neutral, or None if there was not enough data
    growth: str | None
    mood: str | None
    mood_is_weak: bool
    changed: list[str]  # the areas with another direction than in the report before
    price: float | None  # as it was then, not corrected for later splits
    price_date: str | None
    currency: str | None
    rsi: float | None
    volatility: float | None
    pe: float | None
    mood_score: float | None


class History(BaseModel):
    ticker: str
    views: list[View]  # one for each day with a live report, the newest first
    changes: list[str]  # what is different between the two newest


class ComparedPrice(BaseModel):
    currency: str | None
    change: float  # percent, on the shared days
    volatility: float
    max_drawdown: float
    peak_date: str
    low_date: str
    trend: str | None  # positive, negative, mixed, or None if the stock is too young


class ComparedCompany(BaseModel):
    latest_quarter: str | None
    is_financial: bool
    made_loss: bool  # in the last 12 months
    yearly_loss: bool  # in the last full year
    pe_trailing: float | None
    price_to_book: float | None
    quarter_revenue_growth: float | None
    revenue_growth: float | None
    revenue_year_end: str | None
    profit_growth: float | None
    profit_year_end: str | None
    net_margin: float | None
    return_on_equity: float | None
    debt_to_equity: float | None


class ComparedStock(BaseModel):
    ticker: str
    name: str
    exchange: str | None
    price: ComparedPrice
    company: ComparedCompany | None
    source: str
    prices_fetched_at: str
    company_fetched_at: str


class ComparedDay(BaseModel):
    date: str
    first: float  # 100 on the first day
    second: float


class Comparison(BaseModel):
    rows: list[ComparedDay]  # at most a year, only days that both have, the oldest first
    correlation: float | None  # None for two currencies: their markets are not open at the same time
    stocks: list[ComparedStock]  # in the order of the request. There is no winner
    notes: list[str]


class ReportRequest(BaseModel):
    ticker: str


class StartedReport(BaseModel):
    id: str
    ticker: str
    company: str
    mode: str  # "live", "replay" or "demo"
    started_at: str
    reused: bool  # True if somebody asked for the same stock in the last half hour


def read_origins(text):
    """The websites whose pages may use this API in a browser, separated by commas."""
    origins = [origin.strip().rstrip("/") for origin in (text or DEFAULT_ORIGIN).split(",")]
    for origin in origins:
        if not ORIGIN_PATTERN.fullmatch(origin):  # also refuses "*", which would let every website in
            raise ValueError("FRONTEND_ORIGIN must look like https://example.com, with commas between several")
    return origins


def open_answer(answer):
    """The data of a tool with its source and time, or an HTTP error that says whose problem it is."""
    if answer["ok"]:
        return {**answer["data"], "source": answer["source"], "fetched_at": answer["fetched_at"]}
    if answer["error"].startswith("invalid"):
        status = 400  # what the user typed cannot be a ticker or a name
    elif answer["error"].startswith("not enough data"):
        status = 404  # Yahoo does not know it, it is not a company, or it has no prices
    else:
        status = 503  # Yahoo cannot be reached now. The ticker may be fine
    raise HTTPException(status, answer["error"])


def find_stock(text, source=YAHOO):
    return open_answer(source.validate_ticker(text))


def find_matches(text, source=YAHOO):
    answer = source.search_stocks(text)
    if not answer["ok"] and answer["error"].startswith("not enough data"):  # an empty list is a normal answer here
        return {"matches": [], "is_guess": False, "source": answer["source"], "fetched_at": answer["fetched_at"]}
    return open_answer(answer)


def find_prices(text, source=YAHOO):
    ticker = find_stock(text, source)["ticker"]
    prices = open_answer(source.get_prices(ticker))  # the same saved prices the agents use
    rows = prices["rows"]
    for row in rows:
        row.update({name: round(row[name], 4) for name in ("open", "high", "low", "close")})  # a smaller download
    return {"ticker": ticker, **prices, "average_50": average_line(rows, SHORT_DAYS),
            "average_200": average_line(rows, LONG_DAYS), "periods": find_periods(rows), **day_change(rows)}


def compare_stocks(first, second, source=YAHOO):
    """Everything for two stocks side by side, without the LLM."""
    if first.strip().upper() == second.strip().upper():
        raise HTTPException(400, "choose two different stocks")

    def fetch(text, place):
        try:
            stock = find_stock(text, source)
        except HTTPException as error:  # the visitor must know which of the two is wrong
            raise HTTPException(error.status_code, f"the {place} stock: {error.detail}") from None
        return stock, source.get_prices(stock["ticker"]), get_analysis(source.get_fundamentals(stock["ticker"]))

    with ThreadPoolExecutor(2) as pool:
        stocks, prices, analyses = zip(*pool.map(fetch, (first, second), ("first", "second")))
    answer = open_answer(compare([stock["ticker"] for stock in stocks], prices, analyses))
    answer["stocks"] = [
        {**described, **{name: stock[name] for name in ("ticker", "name", "exchange", "source")},
         "prices_fetched_at": price["fetched_at"], "company_fetched_at": analysis["fetched_at"]}
        for described, stock, price, analysis in zip(answer["stocks"], stocks, prices, analyses)]
    return answer


def find_history(memory, text):
    """What we saved ourselves, so it needs no request to Yahoo."""
    ticker = text.strip().upper()
    if not TICKER_PATTERN.fullmatch(ticker):
        raise HTTPException(400, "invalid ticker")
    try:
        return {"ticker": ticker, **memory.load(ticker)}
    except sqlite3.Error:
        raise HTTPException(500, "the past reports cannot be read") from None


def make_live():
    """The real agents. Imported here, because loading them takes seconds and the replay does not need them."""
    from agents.debate import run_debate
    from agents.llm import get_llm
    from agents.manager_agent import build_report
    from analysis.signals import describe_signals, find_signals

    def build(ticker, company, on_data, on_done):
        def on_collected(data):
            on_data(data, describe_signals(find_signals(data)))  # simple rules, so nobody has to wait for the LLM

        return build_report(ticker, company, get_llm, on_done, on_collected)

    def find(text):
        stock = find_stock(text)
        return stock["ticker"], stock["name"]

    def argue(report, on_facts, on_done):
        return run_debate(report, get_llm, on_facts, on_done)

    return Jobs(build, "live", ReportLimits(), remember=Memory().save, argue=argue), find


def make_replay(replay):
    def find(text):
        ticker = text.strip().upper()
        report = replay.load(ticker)
        if report is None:  # the input is not repeated, because it is untrusted text
            raise HTTPException(404, f"replay mode has no saved report for this. It has: {', '.join(replay.tickers())}")
        return ticker, report["company"]

    return Jobs(replay.build, "replay", argue=replay.argue,
                can_argue=lambda about: replay.has_debate(about.ticker)), find


def make_demo():
    """The public demo: only made-up companies, and reports that the real agents wrote about them. No LLM, no internet."""
    replay = Replay(demo.REPORTS)

    def find(text):
        stock = find_stock(text, DEMO)
        return stock["ticker"], stock["name"]

    return Jobs(replay.build, "demo", argue=replay.argue), find, demo.SavedViews(), DEMO


def choose_mode(text):
    """Replay is the default, so nobody uses up the free LLM requests by accident."""
    mode = text or "replay"
    if mode not in ("live", "replay", "demo"):
        raise ValueError("API_MODE must be live, replay or demo")
    if mode == "demo":
        return make_demo()
    return make_live() if mode == "live" else make_replay(Replay())


def create_app(origins, jobs, find, memory=None, source=YAHOO, ip_header=None):
    """find(text) checks what the user typed and returns (ticker, company), or raises an HTTP error.

    ip_header: where the host's proxy writes the visitor's address. Only for a proxy that always sets it itself.
    """
    memory = memory or Memory()

    @asynccontextmanager
    async def lifespan(app):
        yield
        jobs.close()

    app = FastAPI(title="Market Analyst API", lifespan=lifespan,
                  description="For research and learning only, not financial advice.")
    # The one added last sees a request first. CORS is last, so the website can also read refusals.
    app.add_middleware(SmallBodies)
    app.add_middleware(GZipMiddleware, minimum_size=1000)  # it leaves live messages alone
    # This stops other websites in a browser. It does not stop scripts, so the request limits are still needed.
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"], expose_headers=["Retry-After"])
    speed = Window(REQUESTS_PER_MINUTE, 60)
    typing = Window(REQUESTS_PER_MINUTE, 60)  # counted apart, so that typing never blocks a chart or a report

    @app.exception_handler(TooMany)
    async def refuse(request, error):
        return JSONResponse({"detail": str(error)}, error.status, {"Retry-After": str(error.seconds)})

    def count(request, window):
        written = request.headers.get(ip_header) if ip_header else None
        user = name_user(written or (request.client.host if request.client else None))
        if seconds := window.seconds_to_wait(user):
            raise TooMany(f"too many requests, try again in {describe_wait(seconds)}", seconds)
        window.add(user)
        return user

    async def count_typing(request: Request):
        count(request, typing)

    async def find_user(request: Request) -> str:
        """Counts every request. The address comes from the connection: a header could be made up by the visitor.

        Run uvicorn with --no-proxy-headers. Behind a host's proxy all visitors would then look like one user, so
        there CLIENT_IP_HEADER names the header in which exactly that proxy writes the address (see render.yaml).
        """
        return count(request, speed)

    counted = [Depends(find_user)]

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": jobs.mode}

    @app.get("/api/search", dependencies=[Depends(count_typing)])
    def search(q: str) -> Matches:
        """Company stocks on NSE, BSE and the US exchanges for a name or a part of it, also with a typing mistake."""
        return find_matches(q, source)

    # A normal function, not "async": FastAPI then runs it in a thread, so a slow Yahoo does not block other users.
    @app.get("/api/stocks/{ticker}", dependencies=counted)
    def stock(ticker: str) -> Stock:
        return find_stock(ticker, source)

    @app.get("/api/stocks/{ticker}/prices", dependencies=counted)
    def prices(ticker: str) -> PriceHistory:
        """Daily prices and two moving averages for the chart."""
        return find_prices(ticker, source)

    @app.get("/api/compare", dependencies=counted)
    def comparison(first: str, second: str) -> Comparison:
        """Prices and company figures of two stocks side by side."""
        return compare_stocks(first, second, source)

    @app.get("/api/stocks/{ticker}/history", dependencies=counted)
    def history(ticker: str) -> History:
        """What earlier live reports said about this stock, and what changed."""
        return find_history(memory, ticker)

    @app.exception_handler(RequestValidationError)
    async def wrong_request(request, error):
        """FastAPI's own message repeats the input, which is untrusted text."""
        return JSONResponse({"detail": 'send JSON like {"ticker": "TCS.NS"}'}, 422)

    @app.post("/api/reports", status_code=202)
    def start_report(request: ReportRequest, user: Annotated[str, Depends(find_user)]) -> StartedReport:
        """Start a report in the background. Listen to its messages with the returned id."""
        job, reused = jobs.start(*find(request.ticker), user)
        return StartedReport(id=job.id, ticker=job.ticker, company=job.company, mode=jobs.mode,
                             started_at=job.started_at, reused=reused)

    @app.post("/api/reports/{report_id}/debate", status_code=202)
    def start_debate(report_id: str, user: Annotated[str, Depends(find_user)]) -> StartedReport:
        """Let a Bull and a Bear argue about a finished report. Listen to it like to a report, with the new id."""
        about = jobs.get(report_id)
        if about is None or about.kind != "report":
            raise HTTPException(404, "this report does not exist any more, start a new one")
        if not about.finished:
            raise HTTPException(409, "the report is still being written, wait until it is finished")
        if about.read_report() is None:
            raise HTTPException(409, "this report failed, so there is nothing to argue about")
        if not jobs.can_argue(about):
            raise HTTPException(404, "replay mode has no saved debate for this stock")
        job, reused = jobs.start_debate(about, user)
        return StartedReport(id=job.id, ticker=job.ticker, company=job.company, mode=jobs.mode,
                             started_at=job.started_at, reused=reused)

    def find_position(report_id: str, last_event_id: Annotated[str | None, Header()] = None) -> tuple[Job, int]:
        """The report and how many messages the browser already has. It tells us so when it reconnects."""
        job = jobs.get(report_id)
        if job is None:
            raise HTTPException(404, "this report does not exist any more, start a new one")
        seen = int(last_event_id) if last_event_id and re.fullmatch(r"[0-9]{1,4}", last_event_id) else 0
        if job.finished and seen >= len(job.messages):
            raise HTTPException(204)  # everything was sent. This tells a browser to stop reconnecting
        return job, seen

    @app.get("/api/reports/{report_id}/messages", response_class=EventSourceResponse, dependencies=counted)
    async def listen(position: Annotated[tuple[Job, int], Depends(find_position)]) -> AsyncIterable[ServerSentEvent]:
        """Send every message of this report, the old ones first. See api/jobs.py for the kinds."""
        job, sent = position
        while True:
            finished = job.finished  # read before the messages, so the last one cannot be missed
            for kind, text in job.messages[sent:]:
                sent += 1
                yield ServerSentEvent(event=kind, raw_data=text, id=str(sent))
            if finished:
                return
            await asyncio.sleep(LOOK_SECONDS)

    return app


load_dotenv()
app = create_app(read_origins(os.getenv("FRONTEND_ORIGIN")), *choose_mode(os.getenv("API_MODE")),
                 ip_header=os.getenv("CLIENT_IP_HEADER"))
