import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from analysis.fundamentals import get_analysis
from api import main
from api.replay import Replay
from demo import build, source
from demo.companies import COMPANIES, LAST_DAY, SOURCE, make_all_prices, make_fundamentals, make_news
from evaluation.reports import check_report
from tools import news
from tools.news import is_relevant
from tools.ticker import TICKER_PATTERN

TICKERS = sorted(COMPANIES)


@pytest.fixture
def client(monkeypatch):
    """The demo as it runs in public. Any request to Yahoo makes the test fail."""
    for tool in ("validate_ticker", "search_stocks", "get_prices", "get_fundamentals"):
        monkeypatch.setattr(main, tool, lambda *args: pytest.fail("Yahoo was asked"))
    jobs, find, memory, demo_source = main.choose_mode("demo")
    jobs._build = Replay(source.REPORTS, pause=0).build
    with TestClient(main.create_app(["http://localhost:3000"], jobs, find, memory, demo_source)) as client:
        yield client


def read_report(client, ticker):
    started = client.post("/api/reports", json={"ticker": ticker}).json()
    text = client.get(f"/api/reports/{started['id']}/messages").text
    last = [line[6:] for line in text.splitlines() if line.startswith("data: ")][-1]
    return started, json.loads(last)


def test_the_saved_files_are_what_the_code_makes():
    """So nobody can change a price or a headline by hand, and the reports fit the data."""
    prices, market = make_all_prices()
    assert source.tickers() == TICKERS
    assert source.get_market()["data"]["rows"] == market
    for ticker, company in COMPANIES.items():
        assert source.get_prices(ticker)["data"]["rows"] == prices[ticker]
        assert source.get_news(ticker)["data"] == make_news(company)
        assert source.get_fundamentals(ticker)["data"] == make_fundamentals(company, prices[ticker][-1]["close"])


def test_every_ticker_ends_in_dem_and_no_market_of_yahoo_does():
    assert all(TICKER_PATTERN.fullmatch(ticker) and ticker.endswith(".DEM") for ticker in TICKERS)


def test_prices_are_possible():
    prices, market = make_all_prices()
    for rows in (*prices.values(), market):
        assert rows[-1]["date"] == LAST_DAY
        assert all(0 < row["low"] <= min(row["open"], row["close"]) <= max(row["open"], row["close"]) <= row["high"] for row in rows)


def test_the_headlines_name_their_company_and_say_that_they_are_made_up():
    for ticker, company in COMPANIES.items():
        headlines = make_news(company)["headlines"]
        assert all(is_relevant(f"{item['title']} {item['summary']}", ticker, company["name"]) for item in headlines)
        assert {(item["publisher"], item["url"]) for item in headlines} == {("Made-up news", None)}
        assert [item["date"] for item in headlines] == sorted((item["date"] for item in headlines), reverse=True)


def test_a_company_with_a_loss_has_no_pe():
    data = get_analysis(source.get_fundamentals("QUORV.DEM"))["data"]
    assert (data["made_loss"], data["pe_trailing"], data["pe_forward"]) == (True, None, None)


@pytest.mark.parametrize("ticker", TICKERS)
def test_the_saved_reports_belong_to_this_data_and_pass_our_checks(monkeypatch, ticker):
    report = json.loads((source.REPORTS / f"{ticker}.json").read_text())

    class ReportDay(datetime):
        """The texts say how old the news was when they were written, not how old it is today."""

        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat(report["sources"]["news"]["fetched_at"])

    monkeypatch.setattr(news, "datetime", ReportDay)
    fresh = json.loads(json.dumps(build.collect(ticker, COMPANIES[ticker]["name"])["technical"]["data"]))
    assert report["data"]["technical"] == fresh
    assert {item["source"] for item in report["sources"].values()} == {SOURCE}
    agents = check_report(report, 0)["agents"]
    assert len(agents) == 6
    assert [name for name, agent in agents.items() if agent["error"] or agent["unmatched"] or agent["advice"]] == []


@pytest.mark.parametrize("ticker", TICKERS)
def test_every_page_of_a_demo_company_works(client, ticker):
    stock = client.get(f"/api/stocks/{ticker}").json()
    assert (stock["name"], stock["source"]) == (COMPANIES[ticker]["name"], SOURCE)
    prices = client.get(f"/api/stocks/{ticker}/prices").json()
    assert (prices["source"], prices["rows"][-1]["date"], len(prices["average_200"]) > 200) == (SOURCE, LAST_DAY, True)
    assert len(client.get(f"/api/stocks/{ticker}/history").json()["views"]) == len(build.PAST_DAYS)
    started, report = read_report(client, ticker)
    assert (started["mode"], report["mode"], report["ticker"]) == ("demo", "demo", ticker)
    assert client.post(f"/api/reports/{started['id']}/debate").status_code == 202


def test_two_demo_companies_can_be_compared(client):
    answer = client.get("/api/compare", params={"first": TICKERS[0], "second": TICKERS[1]}).json()
    assert answer["correlation"] is not None
    assert [stock["source"] for stock in answer["stocks"]] == [SOURCE, SOURCE]


@pytest.mark.parametrize("text", ["TCS.NS", "AAPL", "../market", "..%2Fmarket", "BRIND"])
def test_the_demo_has_no_real_stock_and_no_other_file(client, text):
    assert client.get(f"/api/stocks/{text}").status_code in (400, 404)
    assert client.post("/api/reports", json={"ticker": text}).status_code in (400, 404)


def test_search_finds_a_company_and_otherwise_offers_all_of_them(client):
    found = client.get("/api/search", params={"q": "nimbrel"}).json()
    assert ([match["ticker"] for match in found["matches"]], found["is_guess"]) == (["NIMBR.DEM"], False)
    other = client.get("/api/search", params={"q": "apple"}).json()
    assert ([match["ticker"] for match in other["matches"]], other["is_guess"]) == (TICKERS, True)
    assert client.get("/api/search", params={"q": "?"}).status_code == 400


def test_a_report_with_a_failed_agent_is_written_again(capsys):
    answers = [{"ok": False, "error": "agent failed"}], [{"ok": True, "error": None}]
    results = iter(answers)
    assert build.repeat("report", lambda: next(results), lambda result: result) is answers[1]
    with pytest.raises(SystemExit):
        build.repeat("report", lambda: answers[0], lambda result: result)
