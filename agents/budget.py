"""Control how many LLM requests are sent. Every real request is counted, also the ones CrewAI repeats by itself.

Budget: the limit for one report. Pace: the speed for all reports of this program together.
"""

import time
from collections import Counter, deque
from threading import Lock

MAX_CALLS = 12  # six agents with two tries each
MANAGER_CALLS = 2  # kept free, so the other agents cannot use up the Manager's calls
MAX_TOKENS = 40_000  # a normal report uses about 12,000
PER_MINUTE = 14  # Gemini's free limit is 15
MINUTE = 61  # seconds, with one second to be safe
MAX_WAIT = 65  # wait for the limit per minute, but not for the limit per day
DEFAULT_WAIT = 30  # if the LLM is busy but does not say for how long


class LimitReached(Exception):
    """No request was sent. The message is written by us, so it is safe to show."""


class Pace:
    """Slows down before the limit per minute is reached, and stops if the LLM asks for a long break."""

    def __init__(self, clock=time.monotonic, sleep=time.sleep):
        self._clock = clock
        self._sleep = sleep
        self._sent = deque()  # when the requests of the last minute were sent
        self._closed_until = 0
        self._lock = Lock()

    def wait(self):
        while (seconds := self._seconds_to_wait()) > 0:
            if seconds > MAX_WAIT:
                minutes = round(seconds / 60)
                raise LimitReached(f"the LLM usage limit was reached, try again in about {minutes} minutes")
            self._sleep(seconds)

    def _seconds_to_wait(self):
        """0 means that the request may be sent now. It is then counted at once."""
        with self._lock:
            now = self._clock()
            while self._sent and now - self._sent[0] >= MINUTE:
                self._sent.popleft()
            seconds = self._closed_until - now
            if len(self._sent) >= PER_MINUTE:
                seconds = max(seconds, self._sent[0] + MINUTE - now)
            if seconds <= 0:
                self._sent.append(now)
            return max(seconds, 0)

    def wait_until_quiet(self):
        """Wait until no request was sent in the last minute, so the next report starts without a delay."""
        with self._lock:
            seconds = self._sent[-1] + MINUTE - self._clock() if self._sent else 0
        if seconds > 0:
            self._sleep(seconds)

    def close(self, seconds):
        """The LLM refused a request and asked us to wait."""
        with self._lock:
            self._closed_until = max(self._closed_until, self._clock() + seconds)


PACE = Pace()


class Budget:
    def __init__(self, make_llm, max_calls=MAX_CALLS, max_tokens=MAX_TOKENS):
        self.calls = Counter()  # requests per agent
        self.tokens = 0
        self._make_llm = make_llm
        self._max_calls = max_calls
        self._max_tokens = max_tokens
        self._lock = Lock()  # the agents run at the same time

    def llm(self, name):
        """An LLM for one agent. It asks this budget before every request."""
        return self._make_llm(on_request=lambda: self._before(name), on_answer=self._after)

    def _before(self, name):
        with self._lock:
            limit = self._max_calls if name == "manager" else self._max_calls - MANAGER_CALLS
            if self.calls.total() >= limit or self.tokens >= self._max_tokens:
                raise LimitReached("this report used all its LLM calls")
            self.calls[name] += 1
        try:
            PACE.wait()  # outside the lock, so other agents do not have to wait for this one
        except LimitReached:
            with self._lock:
                self.calls[name] -= 1  # it was not sent
            raise

    def _after(self, tokens, is_busy, wait):
        with self._lock:
            self.tokens += tokens
        if is_busy:
            PACE.close(wait or DEFAULT_WAIT)
