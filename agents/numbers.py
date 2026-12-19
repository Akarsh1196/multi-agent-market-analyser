"""Check that every figure the LLM writes was given to it."""

import re

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
PERCENT = re.compile(r"\d[\d,]*(?:\.\d+)?(?=\s?(?:%|percent))", re.IGNORECASE)
DIRECTION = re.compile(r"(\d[\d,]*(?:\.\d+)?)%\s+(above|below|higher|lower)", re.IGNORECASE)


def find_numbers(text, pattern=NUMBER):
    """Return each number as (value, decimals). "2,540.5" becomes (2540.5, 1)."""
    numbers = []
    for match in pattern.findall(text):
        plain = match.replace(",", "")
        numbers.append((float(plain), len(plain.partition(".")[2])))
    return numbers


def unknown_numbers(text, facts):
    """Numbers in text that are not in facts. Rounding is allowed: 45 is fine if the fact is 45.3.

    A percentage must match a percentage, so "27%" does not match the day in "2026-10-27".

    Limits: signs are ignored, numbers written as words are not seen, and a correct number
    used for the wrong thing is not noticed.
    """
    unknown = []
    for pattern in (NUMBER, PERCENT):
        known = [value for value, _ in find_numbers(facts, pattern)]
        unknown += [
            value for value, decimals in find_numbers(text, pattern)
            if value not in unknown and not _matches(value, decimals, known)
        ]
    return unknown


def _matches(value, decimals, known):
    return any(abs(value - fact) <= 0.5 * 10**-decimals + 1e-9 for fact in known)


def turned_around(text, facts):
    """Percentages used in the wrong direction, such as "5% above" when the fact says "5% below".

    This matters because the two are different sums: if A is 25% above B, then B is 20% below A.
    """

    def read(source):
        for number, word in DIRECTION.findall(source):
            [(value, decimals)] = find_numbers(number)
            yield value, decimals, "above" if word.lower() in ("above", "higher") else "below"

    known = {"above": [], "below": []}
    for value, _, direction in read(facts):
        known[direction].append(value)
    return [
        f"{value}% {direction}" for value, decimals, direction in read(text)
        if not _matches(value, decimals, known[direction])
    ]
