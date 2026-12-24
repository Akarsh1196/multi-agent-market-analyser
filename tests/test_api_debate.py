import json
from threading import Event

import pytest
from fastapi.testclient import TestClient

from api import main
from api.jobs import Jobs
from api.limits import ReportLimits
from api.replay import Replay
from tests.test_api_reports import REPORT, listen, make_result, start, wait_for

FACTS = [{"number": 1, "area": "risk", "text": "Volatility: 30.00%"}]


def make_debate(ok=True):
    sides = {name: make_result(name) for name in ("bull", "bear")}
    return {"ticker": "FAKE.NS", "company": "Fake Motors", "facts": FACTS, **sides, "manager": make_result("manager", ok)}


def argue_well(report, on_facts, on_done):
    assert report["ticker"] == "FAKE.NS" and report["manager"]["ok"]  # the finished report arrives here
    on_facts(FACTS)
    debate = make_debate()
    for name in ("bear", "bull", "manager"):
        on_done(debate[name])
    return debate


def make_client(argue=argue_well, build=lambda *args: REPORT, limits=None):
    remembered = []
    jobs = Jobs(build, "live", limits, remember=remembered.append, argue=argue)
    return TestClient(main.create_app(["http://localhost:3000"], jobs, lambda text: (text, "Fake Motors"))), jobs, remembered


def finish_report(client):
    report_id = start(client)["id"]
    listen(client, report_id)  # until the end
    return report_id


def ask(client, report_id):
    return client.post(f"/api/reports/{report_id}/debate", headers={"Content-Length": "0"})


def test_a_debate_about_a_finished_report():
    client, _, remembered = make_client()
    report_id = finish_report(client)
    answer = ask(client, report_id)
    assert answer.status_code == 202 and answer.json()["id"] != report_id and answer.json()["ticker"] == "FAKE.NS"
    messages = listen(client, answer.json()["id"])
    assert [kind for _, kind, _ in messages] == ["facts", "agent", "agent", "agent", "report"]
    assert messages[0][2] == {"facts": FACTS} and messages[-1][2] == {**make_debate(), "mode": "live"}
    assert remembered == [REPORT]  # the memory keeps reports, not debates


def test_a_debate_needs_a_finished_report():
    go_on = Event()
    client, _, _ = make_client(build=lambda *args: go_on.wait(5) and REPORT)
    report_id = start(client)["id"]
    assert ask(client, report_id).status_code == 409
    go_on.set()
    listen(client, report_id)
    debate_id = ask(client, report_id).json()["id"]
    for wrong in ("unknown", debate_id):  # no debate about a debate
        assert ask(client, wrong).status_code == 404


def test_a_failed_report_cannot_be_debated():
    client, _, _ = make_client(build=lambda *args: 1 / 0)
    answer = ask(client, finish_report(client))
    assert answer.status_code == 409 and "failed" in answer.json()["detail"]


def test_a_second_visitor_gets_the_same_debate_but_a_failed_one_can_be_repeated():
    results = [False, True]
    client, jobs, _ = make_client(lambda report, on_facts, on_done: make_debate(results.pop(0)), limits=ReportLimits())
    report_id = finish_report(client)
    first = ask(client, report_id).json()
    wait_for(lambda: jobs.get(first["id"]).finished)
    second = ask(client, report_id).json()
    assert second["id"] != first["id"] and not second["reused"]
    wait_for(lambda: jobs.get(second["id"]).finished)
    third = ask(client, report_id).json()
    assert third["id"] == second["id"] and third["reused"] and results == []
    assert start(client)["id"] == report_id  # a debate does not hide the report of the same stock


def test_a_broken_debate_sends_an_end_without_details():
    client, _, _ = make_client(lambda *args: 1 / 0)
    messages = listen(client, ask(client, finish_report(client)).json()["id"])
    assert messages == [("1", "failed", {"error": "the debate failed (ZeroDivisionError)"})]


@pytest.mark.parametrize("is_saved", [True, False])
def test_the_replay_plays_a_saved_debate(tmp_path, is_saved):
    (tmp_path / "reports").mkdir()
    (tmp_path / "debates").mkdir()
    (tmp_path / "reports" / "FAKE.NS.json").write_text(json.dumps(REPORT))
    if is_saved:
        (tmp_path / "debates" / "FAKE.NS.json").write_text(json.dumps(make_debate()))
    replay = Replay(tmp_path / "reports", pause=0)
    with TestClient(main.create_app(["http://localhost:3000"], *main.make_replay(replay))) as client:
        answer = ask(client, finish_report(client))
        if not is_saved:
            assert answer.status_code == 404 and "no saved debate" in answer.json()["detail"]
            return
        messages = listen(client, answer.json()["id"])
        assert [content["agent"] for _, kind, content in messages if kind == "agent"] == ["bull", "bear", "manager"]
        assert messages[-1][2]["mode"] == "replay"


def test_live_mode_really_starts_the_debate_agents(monkeypatch):
    monkeypatch.setattr("agents.manager_agent.build_report", lambda *args: REPORT)
    monkeypatch.setattr("agents.debate.run_debate", lambda report, make_llm, on_facts, on_done: argue_well(report, on_facts, on_done))
    jobs, _ = main.make_live()
    report, _ = jobs.start("FAKE.NS", "Fake Motors", "user")
    wait_for(lambda: report.finished)
    for _ in range(5):
        job, _ = jobs.start_debate(report, "user")
        wait_for(lambda: job.finished)
    assert job.messages[-1][0] == "report" and len(jobs._jobs) == 2
