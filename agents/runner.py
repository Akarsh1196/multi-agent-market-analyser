"""Run one CrewAI agent and make sure its answer has the right structure.

Every agent returns:
{"agent", "ok", "output", "error", "model", "llm_calls"}
"""

from crewai import Agent, Crew, Task

MAX_TRIES = 2  # the first try, plus one retry if the structure is wrong
MAX_SECONDS = 90  # CrewAI may otherwise wait very long when a rate limit is hit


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
    """LLMs often wrap JSON in ```json fences. Keep only the part from the first { to the last }."""
    return text[text.find("{") : text.rfind("}") + 1]


def _explain(error):
    """A short reason for the user. Full messages can contain internal details, so we hide them."""
    message = str(error).lower()
    if "429" in message or "resource_exhausted" in message or "rate limit" in message:
        return "the LLM usage limit was reached, try again later"
    if "api key" in message or "api_key" in message:
        return "the LLM rejected the API key, check .env"
    return f"the LLM call failed ({type(error).__name__})"


def run_agent(name, role, goal, task, schema, llm, check=None):
    """Ask the LLM, then check the answer against the pydantic schema.

    check(output) can raise ValueError for rules that the schema cannot express.
    """
    expected = f"Only one JSON object, no other text, matching this JSON schema: {schema.model_json_schema()}"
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
        except ValueError:  # pydantic errors are ValueErrors too
            # The bad answer is not repeated, because it may contain injected text.
            prompt = f"{task}\n\nYour last answer did not follow the required structure. Follow it exactly."
            continue
        return {
            "agent": name, "ok": True, "output": output.model_dump(), "error": None,
            "model": llm.model, "llm_calls": attempt,
        }
    return make_failure(name, "agent failed: wrong answer structure", llm.model, MAX_TRIES)
