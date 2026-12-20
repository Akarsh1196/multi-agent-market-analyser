"""Limit what one report may use. Every real LLM request is counted, also the ones CrewAI repeats by itself."""

from collections import Counter
from threading import Lock

MAX_CALLS = 12  # six agents with two tries each
MANAGER_CALLS = 2  # kept free, so the other agents cannot use up the Manager's calls
MAX_TOKENS = 60_000


class LimitReached(Exception):
    """This report may not send more requests."""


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
        return self._make_llm(on_request=lambda: self._spend(name), on_tokens=self._add_tokens)

    def _spend(self, name):
        with self._lock:
            limit = self._max_calls if name == "manager" else self._max_calls - MANAGER_CALLS
            if self.calls.total() >= limit or self.tokens >= self._max_tokens:
                raise LimitReached("this report used all its llm calls")
            self.calls[name] += 1

    def _add_tokens(self, count):
        with self._lock:
            self.tokens += count
