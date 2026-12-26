"""Plays back reports that the real agents wrote earlier, with the same messages. No LLM and no internet.

For building the website, for tests and for the public demo. The report says "mode": "replay" and keeps its old data times.
"""

import json
import time

from evaluation.stamp import REPORTS_FOLDER
from evaluation.stocks import load_stocks
from tools.ticker import TICKER_PATTERN

PAUSE_SECONDS = 1  # between two messages, so the live progress can be seen


class Replay:
    def __init__(self, folder=REPORTS_FOLDER, pause=PAUSE_SECONDS):
        self._folder = folder
        self._debates = folder.parent / "debates"
        self._pause = pause

    def tickers(self):
        """Saved reports of the kept-aside stocks are left out: we must not build the website while reading them."""
        kept_aside = {stock["ticker"] for stock in load_stocks()}
        names = {path.stem for path in self._folder.glob("*.json")}
        return sorted(name for name in names - kept_aside if TICKER_PATTERN.fullmatch(name))

    def load(self, ticker):
        """The saved report or None. Only names from tickers() are opened, so no other file can be reached."""
        return json.loads((self._folder / f"{ticker}.json").read_text()) if ticker in self.tickers() else None

    def build(self, ticker, company, on_data, on_done):
        report = self.load(ticker)
        time.sleep(self._pause)
        on_data({name: {"ok": report["data"][name] is not None, **source, "data": report["data"][name]}
                 for name, source in report["sources"].items()}, report["comparison"])
        for result in [*report["agents"].values(), report["manager"]]:
            time.sleep(self._pause)
            on_done(result)
        return report

    def has_debate(self, ticker):
        path = self._debates / f"{ticker}.json"
        return ticker in self.tickers() and path.exists() and json.loads(path.read_text())["manager"]["ok"]

    def argue(self, report, on_facts, on_done):
        """A saved debate. It was held about the same saved report."""
        debate = json.loads((self._debates / f"{report['ticker']}.json").read_text())
        on_facts(debate["facts"])
        for name in ("bull", "bear", "manager"):
            time.sleep(self._pause)
            on_done(debate[name])
        return debate
