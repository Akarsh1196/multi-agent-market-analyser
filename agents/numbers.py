"""Check that every figure the LLM writes was given to it."""

import re

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
PERCENT = re.compile(r"\d[\d,]*(?:\.\d+)?(?=\s?(?:%|percent))", re.IGNORECASE)
FIGURE = r"(\d[\d,]*(?:\.\d+)?)\s?(?:%|percent)"
UP = r"(?:above|higher|up|grew|grown|rose|risen|increased?|growth)"
DOWN = r"(?:below|lower|down|fell|fallen|dropped|declined?|decreased?|shrank)"
BREAKS = r"\s\-\u2010\u2011\u2013"  # a space or one of the hyphens that an LLM may write inside a name
# Finds "5% above", "5% lower", "grew by 5%", "a decline of 5%".
DIRECTIONS = {
    name: re.compile(rf"{FIGURE}\s+{words}\b|\b{words}(?:\s+(?:by|of))?\s+{FIGURE}", re.IGNORECASE)
    for name, words in (("above", UP), ("below", DOWN))
}


def find_numbers(text, pattern=NUMBER):
    """Return each number as (value, decimals). "2,540.5" becomes (2540.5, 1)."""
    numbers = []
    for match in pattern.findall(text):
        plain = match.replace(",", "")
        numbers.append((float(plain), len(plain.partition(".")[2])))
    return numbers


def without_name(text, company):
    """Remove the company's name if it contains a number, such as "3M", so that number is not read as a figure."""
    words = company.split()
    for place, word in enumerate(words):
        if not re.search(r"\d", word):
            continue
        names = [word]
        if not re.search(r"[a-z]", word, re.IGNORECASE):  # a bare number only counts next to another word of the name
            names = [" ".join(pair) for pair in (words[max(place - 1, 0):place + 1], words[place:place + 2]) if len(pair) > 1]
        for name in names:
            parts = [re.escape(part) for part in re.split(rf"[{BREAKS}]+", name) if part]
            pattern = rf"(?<![\w$]){f'[{BREAKS}]?'.join(parts)}(?![\w%]|\.\d)"
            text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
    return text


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

    def read(source, direction):
        return [
            number for groups in DIRECTIONS[direction].findall(source) for number in find_numbers(" ".join(groups))
        ]

    known = {direction: [value for value, _ in read(facts, direction)] for direction in DIRECTIONS}
    wrong = []
    for direction, opposite in (("above", "below"), ("below", "above")):
        for value, decimals in read(text, direction):
            if _matches(value, decimals, known[opposite]) and not _matches(value, decimals, known[direction]):
                wrong.append(f"{value}% {direction}")
    return wrong
