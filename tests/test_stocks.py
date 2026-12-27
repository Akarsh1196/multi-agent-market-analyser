import subprocess
from pathlib import Path

from evaluation.stocks import find_mentions, load_stocks
from tools.ticker import TICKER_PATTERN

ROOT = Path(__file__).resolve().parent.parent
PRACTICE = {"TCS.NS", "AAPL", "HDFCBANK.NS", "TSM"}
# Kept aside for the run of 2026-12-20. We read those reports and fixed the agents, so they are not unseen any more.
SEEN = {"MARUTI.NS", "SUNPHARMA.BO", "AXISBANK.NS", "IDEA.NS", "VGUARD.NS", "CAT", "JPM", "SONY", "RIVN", "WDFC"}
MEDIA = (".gif", ".mp4")  # not text: short symbols turn up in their bytes by chance. Look at these files instead
ALLOWED = ("evaluation/stocks.json", "evaluation/results/")  # the list itself, and results made from it


def project_files():
    """Every file that git tracks or could add, so a new file is checked before its first commit."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    names = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    return [name for name in names if name and not name.startswith(ALLOWED) and not name.endswith(MEDIA) and (ROOT / name).is_file()]


def test_kept_aside_stocks_are_never_named_in_the_project():
    files = project_files()
    assert {"agents/news_agent.py", "agents/runner.py", "CLAUDE.md"} <= set(files)  # the search really looks there
    leaks = {name: found for name in files if (found := find_mentions((ROOT / name).read_text(errors="ignore")))}
    assert leaks == {}


def test_the_list_is_valid():
    tickers = [stock["ticker"] for stock in load_stocks()]
    assert len(set(tickers)) == len(tickers) == 10
    assert all(TICKER_PATTERN.fullmatch(ticker) for ticker in tickers)
    assert not (PRACTICE | SEEN) & set(tickers)
    assert sum(ticker.endswith((".NS", ".BO")) for ticker in tickers) == 5


def test_every_stock_is_found_by_ticker_symbol_and_name():
    for stock in load_stocks():
        symbol = stock["ticker"].split(".")[0]
        for word in (stock["ticker"], symbol, *stock["words"], stock["words"][0].lower()):
            assert find_mentions(f"For example, {word} grew.") == [stock["ticker"]]
    assert find_mentions("The cost rose, so plug the gap. LTD, COSTS and ATM for TCS.NS") == []
