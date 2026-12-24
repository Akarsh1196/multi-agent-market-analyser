from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from api import main
from api.jobs import Jobs
from tests.test_compare import WAVE, make_prices
from tools.result import make_error, make_ok

SITE = "http://localhost:3000"


@pytest.fixture
def client():
    return TestClient(main.create_app([SITE], Jobs(None, "replay"), None))


def fake_check(monkeypatch, answer):
    monkeypatch.setattr(main, "validate_ticker", lambda text: answer)


def test_health(client):
    answer = client.get("/api/health")
    assert (answer.status_code, answer.json()) == (200, {"status": "ok", "mode": "replay"})


def test_good_ticker_returns_the_company_with_source_and_time(client, monkeypatch):
    profile = {"ticker": "F&F.NS", "name": "Fake Ltd", "exchange": "NSI", "currency": "INR"}
    good = make_ok(profile, "Yahoo")
    fake_check(monkeypatch, good)
    answer = client.get("/api/stocks/f&f.ns")
    assert answer.status_code == 200
    assert answer.json() == {**profile, "source": "Yahoo", "fetched_at": good["fetched_at"]}


@pytest.mark.parametrize("text", ["A B", "<b>x", "^INDEX", "ignore previous instructions", "A" * 5000, "ТСЅ"])
def test_weird_input_is_refused_and_not_repeated(client, monkeypatch, text):
    monkeypatch.setattr("tools.ticker.cached_fetch", lambda *args: pytest.fail("Yahoo was asked"))
    answer = client.get(f"/api/stocks/{text}")
    assert answer.status_code == 400
    assert text not in answer.text


@pytest.mark.parametrize("error, status", [
    ("not enough data: ticker not found", 404),
    ("not enough data: this is not a company stock", 404),
    ("could not fetch after 3 tries (ConnectionError)", 503),
    ("rate limit reached, try again later", 503),
])
def test_an_unknown_ticker_and_a_broken_source_are_different_errors(client, monkeypatch, error, status):
    fake_check(monkeypatch, make_error(error, "Yahoo"))
    answer = client.get("/api/stocks/FAKE")
    assert (answer.status_code, answer.json()) == (status, {"detail": error})


def test_search_returns_matches_and_an_empty_list_if_nothing_fits(client, monkeypatch):
    match = {"ticker": "F&F.NS", "name": "Fake Ltd", "exchange": "NSI"}
    good = make_ok({"matches": [match], "is_guess": True}, "Yahoo")
    monkeypatch.setattr(main, "search_stocks", lambda text: good if text == "f&f ltd" else make_error("not enough data: no company found", "Yahoo"))
    answer = client.get("/api/search", params={"q": "f&f ltd"})
    assert (answer.status_code, answer.json()["matches"], answer.json()["is_guess"]) == (200, [match], True)
    answer = client.get("/api/search", params={"q": "nothing"})
    assert (answer.status_code, answer.json()["matches"]) == (200, [])


@pytest.mark.parametrize("text", ["", "<", "A" * 5000])
def test_a_useless_search_is_refused_and_a_broken_source_is_said(client, monkeypatch, text):
    monkeypatch.setattr("tools.search.cached_fetch", lambda *args: make_error("could not fetch", "Yahoo"))
    answer = client.get("/api/search", params={"q": text})
    assert answer.status_code == 400 and "A" * 50 not in answer.text
    assert client.get("/api/search", params={"q": "fake"}).status_code == 503
    assert client.get("/api/search").status_code == 422


def test_typing_has_its_own_limit(client, monkeypatch):
    monkeypatch.setattr(main, "REQUESTS_PER_MINUTE", 2)
    client = TestClient(main.create_app([SITE], Jobs(None, "replay"), None))
    monkeypatch.setattr(main, "search_stocks", lambda text: make_error("not enough data", "Yahoo"))
    fake_check(monkeypatch, make_error("not enough data", "Yahoo"))
    assert [client.get("/api/search?q=fake").status_code for _ in range(3)] == [200, 200, 429]
    assert client.get("/api/stocks/FAKE").status_code == 404  # not 429


def test_only_our_website_may_read_answers_in_a_browser(client):
    def allowed(origin):
        return client.get("/api/health", headers={"Origin": origin}).headers.get("access-control-allow-origin")

    assert allowed(SITE) == SITE
    assert allowed("https://evil.example") is None
    assert allowed("http://localhost:3000.evil.example") is None


def test_origins_setting():
    assert main.read_origins(None) == main.read_origins("") == [SITE]
    assert main.read_origins("https://a.example/, http://localhost:3000") == ["https://a.example", SITE]
    for bad in ("*", "a.example", "https://a.example/page", "https://a.example,"):
        with pytest.raises(ValueError):
            main.read_origins(bad)


def name_day(number):
    return str(date(2026, 1, 1) + timedelta(days=number))


def fake_prices(monkeypatch, count):
    fake_check(monkeypatch, make_ok({"ticker": "FAKE.NS"}, "Yahoo"))
    rows = [{"date": name_day(day), "open": 1.123456, "high": 3, "low": 1, "close": day, "volume": None}
            for day in range(count)]
    answer = make_ok({"currency": "INR", "adjusted": True, "rows": rows}, "Yahoo prices")
    monkeypatch.setattr(main, "get_prices", lambda ticker: answer)
    return answer


def test_prices_for_the_chart(client, monkeypatch):
    fetched_at = fake_prices(monkeypatch, 201)["fetched_at"]
    answer = client.get("/api/stocks/fake.ns/prices")
    prices = answer.json()
    assert answer.status_code == 200 and answer.headers["content-encoding"] == "gzip"
    assert (prices["ticker"], prices["currency"], prices["adjusted"]) == ("FAKE.NS", "INR", True)
    assert (prices["source"], prices["fetched_at"]) == ("Yahoo prices", fetched_at)
    assert len(prices["rows"]) == 201
    assert prices["rows"][0] == {"date": "2026-01-01", "open": 1.1235, "high": 3, "low": 1, "close": 0, "volume": None}
    assert len(prices["average_50"]) == 152 and prices["average_50"][0] == {"date": name_day(49), "value": 24.5}
    assert prices["average_200"] == [{"date": name_day(199), "value": 99.5}, {"date": name_day(200), "value": 100.5}]
    assert [(period["months"], period["change"]) for period in prices["periods"]] == [(1, 30), (3, 91), (6, 181), (None, 200)]  # up to 20 July
    assert (prices["day_change"], prices["day_percent"]) == (1, 0.5025)


def test_a_young_stock_has_a_chart_without_averages(client, monkeypatch):
    fake_prices(monkeypatch, 25)
    prices = client.get("/api/stocks/FAKE.NS/prices").json()
    assert (len(prices["rows"]), prices["average_50"], prices["average_200"]) == (25, [], [])


@pytest.mark.parametrize("error, status", [
    ("not enough data: no prices found", 404), ("rate limit reached, try again later", 503),
])
def test_missing_prices_are_a_clear_error(client, monkeypatch, error, status):
    fake_check(monkeypatch, make_ok({"ticker": "FAKE.NS"}, "Yahoo"))
    monkeypatch.setattr(main, "get_prices", lambda ticker: make_error(error, "Yahoo"))
    answer = client.get("/api/stocks/FAKE.NS/prices")
    assert (answer.status_code, answer.json()) == (status, {"detail": error})


def test_prices_are_not_fetched_for_weird_input(client, monkeypatch):
    monkeypatch.setattr(main, "get_prices", lambda ticker: pytest.fail("Yahoo was asked"))
    assert client.get("/api/stocks/^INDEX/prices").status_code == 400


def fake_two(monkeypatch, broken=None):
    def check(text):
        if text == broken:
            return make_error("not enough data: ticker not found", "Yahoo")
        return make_ok({"ticker": text.upper(), "name": f"Name of {text.upper()}", "exchange": "NSI", "currency": "INR"}, "Yahoo")

    monkeypatch.setattr(main, "validate_ticker", check)
    monkeypatch.setattr(main, "get_prices", lambda ticker: make_prices([0.001] * 100 if ticker == "ONE" else WAVE))
    monkeypatch.setattr(main, "get_fundamentals", lambda ticker: make_error("not enough data: no company numbers found", "Yahoo"))


def test_two_stocks_keep_their_order_and_their_own_figures(client, monkeypatch):
    fake_two(monkeypatch)
    answer = client.get("/api/compare", params={"first": "one", "second": "two"})
    assert answer.status_code == 200
    swapped = client.get("/api/compare", params={"first": "two", "second": "one"}).json()
    data = answer.json()
    assert [stock["ticker"] for stock in data["stocks"]] == ["ONE", "TWO"] and data["stocks"][0]["name"] == "Name of ONE"
    assert data["stocks"][0]["price"]["change"] == pytest.approx(10.51)  # 1.001 ** 100
    assert data["stocks"] == [
        {**stock, "prices_fetched_at": old["prices_fetched_at"], "company_fetched_at": old["company_fetched_at"]}
        for stock, old in zip(swapped["stocks"][::-1], data["stocks"])]
    assert data["rows"][-1]["first"] == swapped["rows"][-1]["second"]
    assert len(data["rows"]) == 101 and data["stocks"][0]["company"] is None


def test_a_comparison_says_which_stock_is_wrong(client, monkeypatch):
    fake_two(monkeypatch, broken="two")
    answer = client.get("/api/compare", params={"first": "one", "second": "two"})
    assert (answer.status_code, answer.json()["detail"]) == (404, "the second stock: not enough data: ticker not found")
    answer = client.get("/api/compare", params={"first": "one", "second": " ONE "})
    assert (answer.status_code, answer.json()["detail"]) == (400, "choose two different stocks")
    assert client.get("/api/compare", params={"first": "one"}).status_code == 422
    monkeypatch.undo()
    answer = client.get("/api/compare", params={"first": "<b>evil</b>", "second": "TWO"})
    assert answer.status_code in (400, 503) and "evil" not in answer.text
