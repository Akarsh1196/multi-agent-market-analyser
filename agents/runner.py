"""Run one CrewAI agent and make sure its answer has the right structure.

Every agent returns:
{"agent", "ok", "output", "error", "model", "llm_calls"}
"""

import re

from crewai import Agent, Crew, Task
from pydantic import ValidationError

MAX_TRIES = 2  # the first try, plus one retry if the structure is wrong
# An extra comma before a closing bracket. JSON text cannot contain a real line break, so a comma
# followed by one is never inside the LLM's sentences. The last } is never inside them either.
EXTRA_COMMA = re.compile(r",(?=\s*\n\s*[}\]]|\s*}$)")
MAX_SECONDS = 90  # CrewAI may otherwise wait very long when a rate limit is hit

# Added to the task of every agent.
RULES = """
- Do not calculate anything. Only repeat figures that are given to you.
- Never tell the reader to buy, sell or hold, never give a price target, and never say what investors should do.
- Do not call a price or a valuation cheap, expensive, high, low, a premium, a bargain or an opportunity.
- Report bad news as clearly as good news. Do not soften it.
- Use simple English. Explain any technical word in a few words."""


class RuleBroken(ValueError):
    """An answer broke one of our rules. The message goes back to the LLM, so never put its own text in it."""


def make_failure(name, error, model=None, llm_calls=0):
    return {"agent": name, "ok": False, "output": None, "error": error, "model": model, "llm_calls": llm_calls}


def _ask(role, goal, task, expected, llm):
    agent = Agent(
        role=role,
        goal=goal,
        backstory="You write for students who are learning about markets. You never give investment advice.",
        llm=llm,
        max_retry_limit=0,  # we count and limit the calls ourselves
        max_execution_time=MAX_SECONDS,
        allow_delegation=False,
    )
    crew = Crew(agents=[agent], tasks=[Task(description=task, expected_output=expected, agent=agent)])
    return crew.kickoff().raw


def _find_json(text):
    """Keep only the part from the first { to the last }, and remove extra commas.

    LLMs often wrap JSON in ```json fences, and gemini-3.1-flash-lite often adds a comma at the end.
    """
    return EXTRA_COMMA.sub("", text[text.find("{") : text.rfind("}") + 1])


def _explain(error):
    """A short reason for the user. Full messages can contain internal details, so we hide them."""
    message = str(error).lower()
    if "429" in message or "resource_exhausted" in message or "rate limit" in message:
        return "the LLM usage limit was reached, try again later"
    if "api key" in message or "api_key" in message:
        return "the LLM rejected the API key, check .env"
    return f"the LLM call failed ({type(error).__name__})"


def _describe_problem(error):
    if isinstance(error, RuleBroken):
        return str(error)
    # Only pydantic's own name for the problem, such as "missing" or "string_too_long".
    reason = error.errors()[0]["type"] if isinstance(error, ValidationError) else "unknown"
    return f"wrong answer structure ({reason})"


def run_agent(name, role, goal, task, schema, llm, check=None):
    """Ask the LLM, then check the answer against the pydantic schema.

    check(output) can raise RuleBroken for rules that the schema cannot express.
    """
    expected = f"Only one JSON object, no other text, matching this JSON schema: {schema.model_json_schema()}"
    task += RULES
    prompt = task
    for attempt in range(1, MAX_TRIES + 1):
        try:
            answer = _ask(role, goal, prompt, expected, llm)
        except Exception as error:
            return make_failure(name, _explain(error), llm.model, attempt)
        try:
            output = schema.model_validate_json(_find_json(answer))
            if check:
                check(output)
        except ValueError as error:  # pydantic errors are ValueErrors too
            # The bad answer is not repeated, because it may contain injected text.
            problem = _describe_problem(error)
            prompt = f"{task}\n\nYour last answer was rejected: {problem}. Fix this."
            continue
        return {
            "agent": name, "ok": True, "output": output.model_dump(), "error": None,
            "model": llm.model, "llm_calls": attempt,
        }
    return make_failure(name, f"agent failed: {problem}", llm.model, MAX_TRIES)
