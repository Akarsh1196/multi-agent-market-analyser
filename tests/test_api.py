import pytest
from fastapi.testclient import TestClient

from api import main
from api.jobs import Jobs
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
