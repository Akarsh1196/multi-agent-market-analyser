from datetime import datetime
from threading import Barrier, Event, Thread

import pytest
from fastapi.testclient import TestClient

from agents import debate
from agents.budget import MAX_CALLS
from api import limits, main
from api.jobs import RUNNING, Jobs
from api.limits import GEMINI_ZONE, ReportLimits, TooMany, Window, describe_wait, name_user

SITE = "http://localhost:3000"
HOUR = 3600


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def good_report(*args):
    return {"manager": {"ok": True}}


def make_jobs(build=good_report, clock=None, today=None):
    clock = clock or Clock()
    today = today or (lambda: datetime(2026, 12, 22, 12, tzinfo=GEMINI_ZONE))
    return Jobs(build, "live", ReportLimits(clock, today), clock), clock


def start_and_wait(jobs, ticker, user="user"):
    job, reused = jobs.start(ticker, "Fake", user)
    jobs._pool.submit(int).result(5)  # one of the two workers is free again
    while not job.finished:
        pass
    return job, reused


def test_a_day_of_reports_fits_in_the_free_llm_limit():
    assert limits.REPORT_REQUESTS == MAX_CALLS and limits.DEBATE_REQUESTS == debate.MAX_CALLS
    assert limits.REQUESTS_PER_DAY <= 500


def test_window_slides_and_users_do_not_share_it():
    clock = Clock()
    window = Window(2, 60, clock)
    window.add("a")
    clock.now += 10
    window.add("a")
    assert window.seconds_to_wait("a") == 50 and window.seconds_to_wait("b") == 0
    clock.now += 50
    assert window.seconds_to_wait("a") == 0  # only the first event is old enough
    window.add("a")
    assert window.seconds_to_wait("a") == 10


def test_window_forgets_old_users():
    clock = Clock()
    window = Window(1, 60, clock)
    for number in range(10_001):
        window.add(str(number))
    clock.now += 61
    window.add("new")
    assert list(window._events) == ["new"]


def test_one_user_can_start_five_reports_an_hour():
    jobs, clock = make_jobs()
    for number in range(5):
        start_and_wait(jobs, f"F{number}")
    clock.now += 20 * 60
    with pytest.raises(TooMany, match="5 reports in the last hour, try again in about 40 minutes") as refused:
        jobs.start("NEW", "Fake", "user")
    assert (refused.value.status, refused.value.seconds) == (429, 2400)
    start_and_wait(jobs, "NEW", "somebody else")
    clock.now += 40 * 60
    start_and_wait(jobs, "NEWER", "user")


def test_all_users_together_can_start_forty_reports_until_gemini_starts_a_new_day():
    day = [datetime(2026, 12, 22, 20, tzinfo=GEMINI_ZONE)]
    jobs, _ = make_jobs(today=lambda: day[0])
    for number in range(40):
        start_and_wait(jobs, f"F{number}", user=str(number))
    with pytest.raises(TooMany, match="try again in about 4 hours") as refused:
        jobs.start("NEW", "Fake", "new user")
    assert (refused.value.status, refused.value.seconds) == (503, 4 * HOUR)
    day[0] = datetime(2026, 12, 23, 0, 1, tzinfo=GEMINI_ZONE)
    start_and_wait(jobs, "NEW", "new user")


def test_debates_and_reports_share_the_requests_of_a_day():
    today = ReportLimits(Clock(), lambda: datetime(2026, 12, 22, 20, tzinfo=GEMINI_ZONE))
    for number in range(30):
        today.check(str(number))
        today.add(str(number))
    for number in range(19):
        today.check(str(number), "debate")
        today.add(str(number), "debate")
    with pytest.raises(TooMany, match="all reports for today are used up"):  # 6 requests are left, a report needs 12
        today.check("new user")
    today.check("new user", "debate")
    today.add("new user", "debate")
    with pytest.raises(TooMany, match="all debates for today are used up, try again in about 4 hours"):
        today.check("new user", "debate")


def test_one_user_can_start_five_debates_an_hour_besides_the_reports():
    today = ReportLimits(Clock(), lambda: datetime(2026, 12, 22, 12, tzinfo=GEMINI_ZONE))
    for _ in range(5):
        today.add("user")
        today.check("user", "debate")
        today.add("user", "debate")
    with pytest.raises(TooMany, match="you started 5 debates in the last hour"):
        today.check("user", "debate")
    today.check("somebody else", "debate")


def test_the_same_stock_is_reused_for_half_an_hour_and_is_not_counted():
    jobs, clock = make_jobs()
    first, reused = start_and_wait(jobs, "FAKE")
    assert reused is False
    for _ in range(10):
        assert jobs.start("FAKE", "Fake", "user") == (first, True)
    clock.now += limits.REUSE_SECONDS
    second, reused = start_and_wait(jobs, "FAKE")
    assert second is not first and reused is False


def test_a_running_report_is_shared():
    go_on = Event()
    jobs, _ = make_jobs(lambda *args: go_on.wait(5) and good_report())
    first, _ = jobs.start("FAKE", "Fake", "a")
    assert jobs.start("FAKE", "Fake", "b") == (first, True)
    go_on.set()


@pytest.mark.parametrize("build", [lambda *args: 1 / 0, lambda *args: {"manager": {"ok": False}}])
def test_a_failed_report_is_not_reused(build):
    jobs, _ = make_jobs(build)
    first, _ = start_and_wait(jobs, "FAKE")
    second, reused = start_and_wait(jobs, "FAKE")
    assert second is not first and reused is False


def test_a_full_queue_is_refused_and_not_counted():
    go_on = Event()
    jobs, _ = make_jobs(lambda *args: go_on.wait(5) and good_report())
    started = [jobs.start(f"F{number}", "Fake", str(number))[0] for number in range(RUNNING + limits.WAITING)]
    for _ in range(6):
        with pytest.raises(TooMany, match="many reports are being written") as refused:
            jobs.start("NEW", "Fake", "user")
    assert refused.value.status == 503
    go_on.set()
    while not all(job.finished for job in started):
        pass
    jobs.start("NEW", "Fake", "user")


def test_requests_at_the_same_moment_cannot_slip_through():
    go_on = Event()
    jobs, _ = make_jobs(lambda *args: go_on.wait(5) and good_report())
    barrier, answers = Barrier(20), []

    def ask(ticker):
        barrier.wait()
        try:
            answers.append(jobs.start(ticker, "Fake", "user")[1])
        except TooMany:
            answers.append("refused")

    threads = [Thread(target=ask, args=(f"F{number}",)) for number in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    go_on.set()
    assert answers.count(False) == 5 and answers.count("refused") == 15


def make_client(jobs, host="203.0.113.7"):
    app = main.create_app([SITE], jobs, lambda text: (text, "Fake Motors"))
    return TestClient(app, client=(host, 5000))


def test_the_website_can_show_why_a_report_was_refused():
    jobs, _ = make_jobs()
    client = make_client(jobs)
    answers = []
    for number in range(6):
        answers.append(client.post("/api/reports", json={"ticker": f"F{number}"}, headers={"Origin": SITE}))
        while any(not job.finished for job in jobs._jobs.values()):
            pass
    assert [answer.status_code for answer in answers] == [202] * 5 + [429]
    assert "5 reports in the last hour" in answers[5].json()["detail"]
    assert answers[5].headers["retry-after"] == "3600"
    assert answers[5].headers["access-control-allow-origin"] == SITE  # otherwise the browser hides the answer
    again = client.post("/api/reports", json={"ticker": "F0"}).json()
    assert again["reused"] is True and again["id"] == answers[0].json()["id"]
    assert again["started_at"] == answers[0].json()["started_at"]


def test_sixty_requests_a_minute_and_a_made_up_address_does_not_help(monkeypatch):
    monkeypatch.setattr(main, "find_stock", lambda text: pytest.fail("Yahoo was asked"))
    client = make_client(make_jobs()[0])
    codes = {client.get("/api/reports/unknown/messages").status_code for _ in range(limits.REQUESTS_PER_MINUTE)}
    assert codes == {404}
    for path in ("/api/reports/unknown/messages", "/api/stocks/FAKE", "/api/stocks/FAKE/prices"):
        answer = client.get(path, headers={"X-Forwarded-For": "198.51.100.1", "Forwarded": "for=198.51.100.1"})
        assert answer.status_code == 429 and "less than a minute" in answer.text
    assert client.post("/api/reports", json={"ticker": "FAKE"}).status_code == 429
    assert client.get("/api/health").status_code == 200  # the hosting service may always ask


def test_the_replay_has_no_report_limits():
    jobs = Jobs(good_report, "replay")
    jobs_started = {start_and_wait(jobs, "FAKE")[0].id for _ in range(10)}
    assert len(jobs_started) == 10


def test_a_large_request_is_refused_before_it_is_read():
    client = make_client(make_jobs()[0])
    huge = client.post("/api/reports", json={"ticker": "A" * 5000}, headers={"Origin": SITE})
    assert huge.status_code == 413 and huge.headers["access-control-allow-origin"] == SITE
    no_size = client.post("/api/reports", content=iter([b'{"ticker":', b'"FAKE"}']))
    assert no_size.status_code == 413


def test_user_names():
    assert name_user("203.0.113.7") == name_user("::ffff:203.0.113.7") == "203.0.113.7"
    assert name_user("2001:db8:1:2:aaaa::1") == name_user("2001:db8:1:2:bbbb::9") != name_user("2001:db8:1:3::1")
    assert name_user(None) == "unknown"


def test_describe_wait():
    assert [describe_wait(seconds) for seconds in (5, 60, 150, 3600, 9000)] == [
        "less than a minute", "about 1 minute", "about 2 minutes", "about 1 hour", "about 2 hours"]
