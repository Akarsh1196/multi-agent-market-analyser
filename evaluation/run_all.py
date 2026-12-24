"""Run every evaluation, one after the other, and write the results page.

Run:  make eval      (about 200 of Gemini's 500 free requests a day, and about 30 minutes)
"""

import sys

from evaluation import backtest, bad_news, debate, finbert, injection, page, reports
from evaluation.stamp import make_stamp

# The kept-aside half of each test. All parts share one program, so together they respect the limit per minute.
PARTS = {
    "backtest": (backtest.main, []),
    "finbert": (finbert.main, []),
    "reports": (reports.main, []),
    "bad news": (bad_news.main, ["--size", "full", "--split", "test"]),
    "injection": (injection.main, ["--split", "test"]),
    "debate": (debate.main, []),  # after the reports, because it argues about them
}


def main():
    if make_stamp()["uncommitted_changes"]:
        sys.exit("[FAILED] commit your changes first, so the results belong to one exact version of the code")
    failed = []
    for name, (run, options) in PARTS.items():
        print(f"\n===== {name} =====", flush=True)
        try:
            run(options)
        except SystemExit as error:  # one failed part must not stop the others
            print(error)
            failed.append(name)
        except Exception as error:
            print(f"[FAILED] {type(error).__name__}")
            failed.append(name)
    page.main()
    if failed:
        sys.exit(f"[FAILED] {', '.join(failed)}. The page still shows the older result of these parts.")


if __name__ == "__main__":
    main()
