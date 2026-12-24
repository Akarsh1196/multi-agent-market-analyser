import pytest

from agents.runner import NO_ANSWER, make_failure
from evaluation import patience

GOOD = {**make_failure("news", None), "ok": True}
LOST = make_failure("news", NO_ANSWER)


@pytest.fixture
def waits(monkeypatch):
    seen = []
    monkeypatch.setattr(patience, "WAIT_SECONDS", 60)
    monkeypatch.setattr(patience.time, "sleep", seen.append)
    return seen


def ask(*answers):
    answers = list(answers)
    return patience.until_answered(lambda: answers.pop(0))


def test_a_missing_answer_is_asked_for_again_later(waits):
    assert ask(GOOD) == (GOOD, 0) and waits == []
    assert ask(LOST, LOST, GOOD) == (GOOD, 2) and waits == [60, 60]


def test_it_gives_up_in_the_end(waits):
    assert ask(*[LOST] * patience.ROUNDS, GOOD) == (LOST, patience.ROUNDS - 1)
    assert len(waits) == patience.ROUNDS - 1


@pytest.mark.parametrize("error", ["agent failed: wrong answer structure", "the LLM usage limit was reached, try again later"])
def test_a_bad_answer_or_a_reached_limit_is_never_repeated(waits, error):
    bad = make_failure("news", error)
    assert ask(bad, GOOD) == (bad, 0) and waits == []
