"""Write calculated numbers as text for the LLM, and check the figures in its answer."""

from agents.numbers import turned_around, unknown_numbers
from agents.runner import RuleBroken

MISSING = "not enough data"


def show(value, unit=""):
    return MISSING if value is None else f"{value:,.2f}{unit}"


def compare(value):
    """-2.5 becomes "2.50% below". Python decides the direction, not the LLM."""
    return MISSING if value is None else f"{abs(value):.2f}% {'below' if value < 0 else 'above'}"


def change(value, than):
    """4.5 becomes "4.50% higher than ..."."""
    return MISSING if value is None else f"{abs(value):.2f}% {'lower' if value < 0 else 'higher'} than {than}"


def money(value, currency):
    """2670210000000 becomes "2.67 trillion INR"."""
    if value is None:
        return MISSING
    for size, word in ((1e12, " trillion"), (1e9, " billion"), (1e6, " million")):
        if abs(value) >= size:
            return f"{value / size:,.2f}{word} {currency or ''}".rstrip()
    return f"{value:,.2f} {currency or ''}".rstrip()


def check_figures(output, facts):
    """Reject an answer with figures that are not in the facts, or that are used the wrong way round."""
    text = " ".join(output.model_dump().values())
    # Naming the figure is safe: it is only a number, so it cannot carry injected text.
    if unknown := unknown_numbers(text, facts):
        raise RuleBroken(f"it used the figure {unknown[0]:g}, which is not in the facts. Do not calculate")
    if wrong := turned_around(text, facts):
        raise RuleBroken(f'it said "{wrong[0]}", but the facts give the opposite direction')
