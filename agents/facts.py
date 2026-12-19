"""Write calculated numbers as text for the LLM, and check the figures in its answer."""

from agents.numbers import turned_around, unknown_numbers
from agents.runner import RuleBroken

MISSING = "not enough data"


def show(value, unit=""):
    return MISSING if value is None else f"{value:,.2f}{unit}"


def compare(value):
    """-2.5 becomes "2.50% below". Python decides the direction, not the LLM."""
    return MISSING if value is None else f"{abs(value):.2f}% {'below' if value < 0 else 'above'}"


def check_figures(output, facts):
    """Reject an answer with figures that are not in the facts, or that are used the wrong way round."""
    text = " ".join(output.model_dump().values())
    if unknown_numbers(text, facts):
        raise RuleBroken("it contained a figure that is not in the facts")
    if turned_around(text, facts):
        raise RuleBroken("a percentage was turned around, keep above and below exactly as in the facts")
