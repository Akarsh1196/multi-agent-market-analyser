"""Check that every figure the LLM writes was given to it."""

import re

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def find_numbers(text):
    """Return each number as (value, decimals). "2,540.5" becomes (2540.5, 1)."""
    numbers = []
    for match in NUMBER.findall(text):
        plain = match.replace(",", "")
        numbers.append((float(plain), len(plain.partition(".")[2])))
    return numbers


def unknown_numbers(text, facts):
    """Numbers in text that are not in facts. Rounding is allowed: 45 is fine if the fact is 45.3.

    Limits: signs are ignored, numbers written as words are not seen, and a correct number
    used for the wrong thing is not noticed.
    """
    known = [value for value, _ in find_numbers(facts)]
    return [
        value for value, decimals in find_numbers(text)
        if not any(abs(value - fact) <= 0.5 * 10**-decimals + 1e-9 for fact in known)
    ]
