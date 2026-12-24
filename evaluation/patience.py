"""Ask again later if no answer came, for example because the internet was gone or the computer slept.

Only for the tests of single agents: there, a missing answer says nothing about the agent.
In a full report it is part of the result, so evaluation/reports.py does not use this.
"""

import time

from agents.runner import NO_ANSWER

ROUNDS = 5
WAIT_SECONDS = 60


def until_answered(ask):
    """Returns the answer of ask() and how often it was asked again.

    An answer that broke our rules is never repeated, because that would hide a real problem.
    """
    for again in range(ROUNDS):
        if again:
            time.sleep(WAIT_SECONDS)
        answer = ask()
        if answer["error"] != NO_ANSWER:
            break
    return answer, again
