"""Limits, so that one visitor or one busy day cannot use up the free LLM requests.

There is no login, so a "user" is an internet address. People behind the same router share one.
Everything is counted in memory: a restart of the server starts from zero. Gemini's own limit still holds then.
"""

import ipaddress
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

REPORTS_PER_HOUR = 5  # new reports for one user
DEBATES_PER_HOUR = 5  # and new debates
REPORT_REQUESTS, DEBATE_REQUESTS = 12, 6  # LLM requests at most
REQUESTS_PER_DAY = 480  # for all users together: 40 reports, or 30 reports and 20 debates. Gemini's free limit is 500
REQUESTS_PER_MINUTE = 60  # any request of one user, because a ticker check or a chart asks Yahoo
REUSE_SECONDS = 30 * 60  # the same stock again: show the report that is already there
WAITING = 5  # reports in the queue
MAX_BODY_BYTES = 1000  # {"ticker": "TCS.NS"} needs 20
GEMINI_ZONE = ZoneInfo("America/Los_Angeles")  # its limit per day starts again at midnight there


class TooMany(Exception):
    """The request is refused for now. The message is written by us, so it is safe to show."""

    def __init__(self, message, seconds, status=429):
        super().__init__(message)
        self.seconds = max(1, round(seconds))
        self.status = status  # 429: this user asked too often, 503: it is full for everybody


def describe_wait(seconds):
    for size, name in ((3600, "hour"), (60, "minute")):
        if seconds >= size:
            count = round(seconds / size)
            return f"about {count} {name}{'s' if count > 1 else ''}"
    return "less than a minute"


def name_user(host):
    """One home often owns a whole block of IPv6 addresses (/64), so the block counts as one user."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host or "unknown"
    if address.version == 6 and not address.ipv4_mapped:
        return str(ipaddress.ip_network((address, 64), strict=False))
    return str(getattr(address, "ipv4_mapped", None) or address)


class Window:
    """At most `limit` events per user in any `seconds`."""

    def __init__(self, limit, seconds, clock=time.monotonic):
        self._limit = limit
        self._seconds = seconds
        self._clock = clock
        self._events = defaultdict(deque)

    def seconds_to_wait(self, user):
        events, now = self._events[user], self._clock()
        while events and now - events[0] >= self._seconds:
            events.popleft()
        return events[0] + self._seconds - now if len(events) >= self._limit else 0

    def add(self, user):
        if len(self._events) > 10_000:  # forget users who were not here lately, so the memory cannot fill up
            now = self._clock()
            for old in [name for name, events in self._events.items()
                        if not events or now - events[-1] >= self._seconds]:
                del self._events[old]
        self._events[user].append(self._clock())


class ReportLimits:
    """The limits for everything that uses the LLM. Jobs calls both functions while it holds its lock."""

    def __init__(self, clock=time.monotonic, today=lambda: datetime.now(GEMINI_ZONE)):
        self._users = {"report": Window(REPORTS_PER_HOUR, 3600, clock), "debate": Window(DEBATES_PER_HOUR, 3600, clock)}
        self._costs = {"report": REPORT_REQUESTS, "debate": DEBATE_REQUESTS}
        self._today = today
        self._day = None
        self._used = 0  # LLM requests, counted as if each report and debate needed all of its tries

    def check(self, user, kind="report"):
        now = self._today()
        if now.date() != self._day:
            self._day, self._used = now.date(), 0
        if self._used + self._costs[kind] > REQUESTS_PER_DAY:
            midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), GEMINI_ZONE)
            seconds = midnight.timestamp() - now.timestamp()
            raise TooMany(f"all {kind}s for today are used up, try again in {describe_wait(seconds)}", seconds, 503)
        if seconds := self._users[kind].seconds_to_wait(user):
            count = REPORTS_PER_HOUR if kind == "report" else DEBATES_PER_HOUR
            raise TooMany(f"you started {count} {kind}s in the last hour, try again in {describe_wait(seconds)}", seconds)

    def add(self, user, kind="report"):
        self._used += self._costs[kind]
        self._users[kind].add(user)


class SmallBodies:
    """Refuses a large request before it is read into memory."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            size = dict(scope["headers"]).get(b"content-length", b"")
            if not size.isdigit() or int(size) > MAX_BODY_BYTES:  # no size given: we cannot know, so refuse
                await send({"type": "http.response.start", "status": 413,
                            "headers": [(b"content-type", b"application/json")]})
                await send({"type": "http.response.body", "body": b'{"detail":"the request is too large"}'})
                return
        await self.app(scope, receive, send)
