"""Remembers what past live reports said about a stock, in one small SQLite file on this computer.

One row for each stock and day: the directions, the price and a few figures, all calculated by Python.
It keeps no headlines, no texts of the LLM, and nothing about the visitors or how a report was made.
"""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from analysis.history import describe_change, find_changed, make_view

PATH = Path(__file__).resolve().parent.parent / "data" / "memory.sqlite3"  # git ignores this folder
SHOWN = 20  # reports of one stock, the newest first

TABLE = """CREATE TABLE IF NOT EXISTS views (
    ticker TEXT, day TEXT, trend TEXT, growth TEXT, mood TEXT, mood_is_weak INTEGER,
    price REAL, price_date TEXT, currency TEXT, rsi REAL, volatility REAL, pe REAL, mood_score REAL,
    PRIMARY KEY (ticker, day))"""
SAVE = """INSERT OR REPLACE INTO views VALUES (:ticker, :day, :trend, :growth, :mood, :mood_is_weak,
    :price, :price_date, :currency, :rsi, :volatility, :pe, :mood_score)"""


class Memory:
    """Every call opens the file again, because reports are written in different threads."""

    def __init__(self, path=None, today=lambda: datetime.now(timezone.utc).date().isoformat()):
        self._path = path or PATH
        self._today = today

    def save(self, report):
        """A second report on the same day (UTC) replaces the first one."""
        view = make_view(report)
        if view is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as database, database:  # the second one commits
            database.execute(TABLE)
            database.execute(SAVE, {**view, "ticker": report["ticker"], "day": self._today()})

    def load(self, ticker):
        """The past views, the newest first, and what changed between the two newest."""
        views = self._read(ticker)
        for new, old in zip(views, views[1:]):
            new["changed"] = find_changed(new, old)
        return {"views": views[:SHOWN], "changes": describe_change(*views[:2]) if len(views) > 1 else []}

    def _read(self, ticker):
        if not self._path.exists():
            return []
        with closing(sqlite3.connect(self._path)) as database:
            database.row_factory = sqlite3.Row
            database.execute(TABLE)
            # One more than shown, so the oldest one shown can be compared too.
            rows = database.execute("SELECT * FROM views WHERE ticker = ? ORDER BY day DESC LIMIT ?", (ticker, SHOWN + 1))
            return [{**row, "changed": []} for row in rows]
