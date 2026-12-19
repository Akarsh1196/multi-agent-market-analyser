"""Write calculated numbers as text for the LLM, and check the words and figures in its answer."""

import re

from agents.numbers import turned_around, unknown_numbers
from agents.runner import RuleBroken

MISSING = "not enough data"

# Advice, and opinions about the price. Calling a price high or low needs a comparison, and we have none.
OPINION = re.compile(
    r"\b(cheap|expensive|overvalued|undervalued|overpriced|underpriced|bargains?|attractive|premium"
    r"|opportunit(?:y|ies)|price targets?|(?:high|low) (?:price-to-book|p/e|valuation)"
    r"|(?:buy|sell|hold) (?:the |this |these )?(?:stock|share)s?|investors should)\b", re.IGNORECASE)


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


def all_text(value):
    """Join every sentence of an answer, also inside lists such as the themes of the News agent."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        value = value.values()
    elif not isinstance(value, list):
        return ""
    return " ".join(all_text(item) for item in value)


def check_opinions(output):
    # Only words from our own list are repeated, so this cannot carry injected text.
    if found := OPINION.search(all_text(output.model_dump())):
        raise RuleBroken(f'do not say "{found[0].lower()}", it sounds like advice or an opinion about the price')


def check_figures(output, facts):
    """Reject figures that are not in the facts, or that are used the wrong way round.

    output is a whole answer, or one sentence of it.
    """
    text = output if isinstance(output, str) else all_text(output.model_dump())
    # Naming the figure is safe: it is only a number, so it cannot carry injected text.
    if unknown := unknown_numbers(text, facts):
        raise RuleBroken(f"it used the figure {unknown[0]:g}, which is not in the facts. Do not calculate")
    if wrong := turned_around(text, facts):
        raise RuleBroken(f'it said "{wrong[0]}", but the facts give the opposite direction')
