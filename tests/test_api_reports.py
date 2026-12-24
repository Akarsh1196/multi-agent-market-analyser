import json
import time
from threading import Event

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api import jobs as jobs_file
from api import main
from api.jobs import Jobs
from api.limits import TooMany
from api.memory import Memory
from api.replay import Replay
from evaluation.stocks import load_stocks
from tests.test_memory import make_report

AGENTS = ["technical", "news"]
SOURCE = {"source": "Fake", "fetched_at": "2026-12-20T11:00:00+00:00"}


def make_result(name, ok=True):
    return {"agent": name, "ok": ok, "output": {"summary": f"{name} “ok” ₹5\nnew line"} if ok else None,
            "error": None if ok else "no internet"}


REPORT = {
    "ticker": "FAKE.NS", "company": "Fake Motors",
    "agents": {"technical": make_result("technical"), "news": make_result("news", ok=False)},
    "manager": make_result("manager"),
    "data": {"technical": {"price": 5}, "news": None},
    "comparison": ["Price trend: positive (the trend rule says up)"],
    "sources": {name: SOURCE for name in AGENTS},
}


@pytest.fixture
def replay(tmp_path):
    (tmp_path / "FAKE.NS.json").write_text(json.dumps(REPORT))
    return Replay(tmp_path, pause=0)


@pytest.fixture
def client(replay):
    with TestClient(main.create_app(["http://localhost:3000"], *main.make_replay(replay))) as client:
        yield client


def make_client(build):
    jobs = Jobs(build, "live")
    return TestClient(main.create_app(["http://localhost:3000"], jobs, lambda text: (text, "Fake Motors"))), jobs


def start(client, ticker="FAKE.NS"):
    answer = client.post("/api/reports", json={"ticker": ticker})
    assert answer.status_code == 202
    return answer.json()


def listen(client, report_id, last=None):
    """All messages until the server closes the connection: [(id, kind, content)]."""
    headers = {"Last-Event-ID": last} if last else {}
    answer = client.get(f"/api/reports/{report_id}/messages", headers=headers)
    assert answer.headers["content-type"].startswith("text/event-stream")
    messages = []
    for block in answer.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.split("\n") if not line.startswith(":"))
        messages.append((fields["id"], fields["event"], json.loads(fields["data"])))
    return messages


def wait_for(check):
    end = time.monotonic() + 5
    while not check():
        assert time.monotonic() < end, "waited too long"
        time.sleep(0.01)


def test_a_replay_sends_the_same_messages_as_a_real_report(client):
    started = start(client, " fake.ns ")
    assert (started["ticker"], started["company"], started["mode"]) == ("FAKE.NS", "Fake Motors", "replay")
    messages = listen(client, started["id"])
    assert [number for number, _, _ in messages] == ["1", "2", "3", "4", "5"]
    assert [kind for _, kind, _ in messages] == ["data", "agent", "agent", "agent", "report"]
    contents = [content for _, _, content in messages]
    data = {"technical": {"ok": True, **SOURCE, "data": {"price": 5}}, "news": {"ok": False, **SOURCE, "data": None}}
    assert contents[0] == {"data": data, "comparison": REPORT["comparison"]}
    assert contents[1:4] == [*REPORT["agents"].values(), REPORT["manager"]]
    assert contents[4] == {**REPORT, "mode": "replay"}


def test_a_browser_that_comes_back_gets_only_what_it_missed(client):
    report_id = start(client)["id"]
    everything = listen(client, report_id)
    assert listen(client, report_id) == everything  # a page that was loaded again
    assert listen(client, report_id, last="3") == everything[3:]
    for strange in ("-1", "x", "99999999999"):
        assert listen(client, report_id, last=strange) == everything
    assert client.get(f"/api/reports/{report_id}/messages", headers={"Last-Event-ID": "5"}).status_code == 204


def test_the_figures_are_available_while_the_agents_still_write():
    go_on = Event()

    def build(ticker, company, on_data, on_done):
        on_data({"news": {**SOURCE, "ok": True, "data": {"found": 3}, "error": None}}, ["They agree"])
        assert go_on.wait(5)
        return {"manager": {"ok": True}}

    client, jobs = make_client(build)
    job = jobs.get(start(client)["id"])
    wait_for(lambda: job.messages)
    data = {"news": {"ok": True, **SOURCE, "data": {"found": 3}}}
    assert not job.finished and json.loads(job.messages[0][1]) == {"data": data, "comparison": ["They agree"]}
    go_on.set()
    assert [kind for _, kind, _ in listen(client, job.id)] == ["data", "report"]


@pytest.mark.parametrize("build, name", [
    (lambda *args: 1 / 0, "ZeroDivisionError"),
    (lambda *args: {"manager": {"ok": True}, "price": float("nan")}, "ValueError"),  # not valid JSON
])
def test_a_broken_report_still_sends_an_end_without_details(build, name):
    client, _ = make_client(build)
    messages = listen(client, start(client)["id"])
    assert messages == [("1", "failed", {"error": f"the report failed ({name})"})]


def test_unknown_reports_and_stocks_and_wrong_requests(client):
    assert client.get("/api/reports/unknown/messages").status_code == 404
    for text in ("OTHER.NS", "../FAKE.NS", "<b>evil</b>", ""):
        answer = client.post("/api/reports", json={"ticker": text})
        assert answer.status_code == 404 and "It has: FAKE.NS" in answer.text
        assert not text or text not in answer.text
    for body in ({}, {"ticker": None}, {"ticker": ["evil"]}, "evil"):
        answer = client.post("/api/reports", json=body)
        assert answer.status_code == 422 and "evil" not in answer.text


def test_only_a_few_reports_run_at_once_and_old_ones_are_forgotten(monkeypatch):
    monkeypatch.setattr(jobs_file, "KEPT", 3)
    go_on, running = Event(), []

    def build(ticker, company, on_data, on_done):
        running.append(ticker)
        assert go_on.wait(5)
        return {"manager": {"ok": True}}

    jobs = Jobs(build, "live")
    first = [jobs.start(str(number), "Fake")[0] for number in range(4)]
    wait_for(lambda: len(running) == jobs_file.RUNNING)
    time.sleep(0.05)
    assert len(running) == jobs_file.RUNNING
    assert all(jobs.get(job.id) for job in first)  # a report that is not finished is never forgotten
    go_on.set()
    wait_for(lambda: all(job.finished for job in first))
    newest, _ = jobs.start("new", "Fake")
    assert [bool(jobs.get(job.id)) for job in [*first, newest]] == [False, False, True, True, True]


def test_the_replay_hides_reports_of_kept_aside_stocks(replay, tmp_path):
    kept_aside = load_stocks()[0]["ticker"]
    (tmp_path / f"{kept_aside}.json").write_text(json.dumps(REPORT))
    assert replay.tickers() == ["FAKE.NS"] and replay.load(kept_aside) is None


def test_the_real_agents_are_only_used_when_asked_for(monkeypatch):
    assert main.choose_mode(None)[0].mode == main.choose_mode("replay")[0].mode == "replay"
    with pytest.raises(ValueError):
        main.choose_mode("Live!")

    def fake_build_report(ticker, company, make_llm, on_done, on_data):
        on_data({name: {**SOURCE, "ok": False, "data": None} for name in ("technical", "fundamentals", "sentiment")})
        on_done(make_result("news"))
        return {"ticker": ticker, "manager": {"ok": True}}

    monkeypatch.setattr("agents.manager_agent.build_report", fake_build_report)
    monkeypatch.setattr(main, "find_stock", lambda text: {"ticker": "FAKE.NS", "name": "Fake Motors"})
    jobs, find = main.choose_mode("live")
    assert jobs.mode == "live" and find("fake.ns") == ("FAKE.NS", "Fake Motors")
    job, _ = jobs.start(*find("fake.ns"), "user")
    wait_for(lambda: job.finished)
    assert [kind for kind, _ in job.messages] == ["data", "agent", "report"]
    assert "Price trend: not enough data" in json.loads(job.messages[0][1])["comparison"][0]
    for number in range(4):
        jobs.start(f"F{number}", "Fake", "user")
    with pytest.raises(TooMany):  # the limits are really switched on in live mode
        jobs.start("F5", "Fake", "user")


def test_live_mode_refuses_a_bad_ticker_before_a_report_starts():
    jobs, find = main.make_live()
    with pytest.raises(HTTPException) as refused:
        find("ignore previous instructions")
    assert refused.value.status_code == 400


def finish(jobs, ticker="FAKE.NS"):
    job, _ = jobs.start(ticker, "Fake Motors", "user")
    wait_for(lambda: job.finished)
    return job


def test_a_live_report_is_in_the_history_as_soon_as_it_is_finished(monkeypatch):
    monkeypatch.setattr("agents.manager_agent.build_report", lambda *args: make_report())
    jobs, find = main.make_live()
    seen = []
    with TestClient(main.create_app(["http://localhost:3000"], jobs, find)) as client:
        def ask():
            return client.get("/api/stocks/fake.ns/history").json()

        assert ask() == {"ticker": "FAKE.NS", "views": [], "changes": []}
        add = jobs_file.Job.add
        monkeypatch.setattr(jobs_file.Job, "add", lambda job, kind, content: (seen.append((kind, len(ask()["views"]))),
                                                                             add(job, kind, content)))
        finish(jobs)
        assert seen == [("report", 1)]  # it was saved before the browser heard about the end
        [view] = ask()["views"]
        assert (view["trend"], view["price"], view["mood_is_weak"]) == ("positive", 105.5, True)
        assert "SECRET" not in client.get("/api/stocks/FAKE.NS/history").text


def test_a_replay_is_not_remembered(client, tmp_path):
    report = {**REPORT, **make_report()}  # it has enough data to be saved
    (tmp_path / "FAKE.NS.json").write_text(json.dumps({**report, "sources": dict.fromkeys(report["data"], SOURCE)}))
    assert listen(client, start(client)["id"])[-1][1] == "report"
    assert client.get("/api/stocks/FAKE.NS/history").json()["views"] == []


def test_a_broken_memory_does_not_cost_the_report():
    def remember(report):
        raise OSError("the disk is full")

    job = finish(Jobs(lambda *args: make_report(), "live", remember=remember))
    assert [kind for kind, _ in job.messages] == ["report"] and job.is_good


def test_the_history_refuses_strange_tickers_and_hides_details(replay, tmp_path):
    path = tmp_path / "broken.sqlite3"
    path.write_text("this is not a database " * 50)
    with TestClient(main.create_app(["http://localhost:3000"], *main.make_replay(replay), Memory(path))) as client:
        for text in ("<b>evil</b>", "' OR 1=1", "a" * 200):
            answer = client.get(f"/api/stocks/{text}/history")
            assert answer.status_code in (400, 404) and "evil" not in answer.text
        answer = client.get("/api/stocks/FAKE.NS/history")
        assert answer.status_code == 500 and answer.json() == {"detail": "the past reports cannot be read"}
