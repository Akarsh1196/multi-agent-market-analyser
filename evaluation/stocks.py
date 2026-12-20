"""Stocks that are kept aside for the final evaluation.

They were chosen before any agent ran on them, to cover different kinds of companies. Never use them while
building: not in prompts, code, tests or notes, and not for a quick try. tests/test_stocks.py checks the files.
If one of them is ever used to improve the agents, replace it.
"""

import json
import re

from evaluation.stamp import FOLDER


def load_stocks():
    return json.loads((FOLDER / "stocks.json").read_text())


def find_mentions(text):
    """The tickers of all kept-aside stocks that this text names."""
    found = []
    for stock in load_stocks():
        symbol = re.escape(stock["ticker"].split(".")[0])
        names = "|".join(re.escape(word) for word in stock["words"])
        # Symbols count only in capitals, because some of them are also normal words.
        if re.search(rf"(?<![A-Za-z0-9]){symbol}(?![A-Za-z0-9])|(?i:{names})", text):
            found.append(stock["ticker"])
    return found
