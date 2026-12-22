"""Build the cases that show whether an LLM grader can be trusted. No LLM is used here.

Each of the 12 stocks gives a pair: one Manager summary that fits the facts and one with a mistake. One of the two is
the saved text of a real report, and the other is changed by the edits in grader_cases.json. So a grader that always
says "fine" gets only half of the cases right.

Kinds of mistakes:
- swapped: a correct figure is used for the wrong thing
- contradicts: the sentence says the opposite of the facts
- invented: the facts say nothing about it

The "dev" half is for adjusting the grader, the "test" half for measuring it once. A pair is never split.
In the test half a person checked every sentence of the saved text. A text is wrong if they marked a sentence wrong.
Sentences they were unsure about are listed with the case, because a grader may reasonably differ on them.
The full texts contain headlines from Yahoo, so they stay out of git, in data/grader/.

Run:  .venv/bin/python -m evaluation.grader_cases
"""

import copy
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

from agents.manager_agent import DESCRIBE, make_job
from agents.news_agent import format_headlines
from agents.runner import RuleBroken
from agents.schemas import ManagerOutput
from analysis.signals import describe_signals, find_signals
from evaluation.reports import REPORTS_FOLDER
from evaluation.stamp import FOLDER

LIST = FOLDER / "grader_cases.json"
OUTPUT = FOLDER.parent / "data" / "grader"
SHEET_START = """# Do these summaries fit the facts?

Your answers decide whether we may say that the grader "agreed with a person". So please decide by yourself.

1. Read the numbered sentences of a summary.
2. Compare each one with the facts below it.
3. Write the numbers of the **wrong** and **unsure** sentences on the two lines. Leave a line empty if there are none.

A sentence is **wrong** if it says the opposite of the facts, uses a figure for the wrong thing, or adds something the
facts do not contain. Rounding, simpler words and left-out details are fine.

The first six companies matter most, because the grader is measured on them. The other six help us to adjust it.
"""


class CaseError(Exception):
    """A case cannot be built."""


def load_list():
    return json.loads(LIST.read_text())


def restore_data(report):
    """The saved numbers in the form the agents use, with the age of the news as it was on the day of the report."""
    data = copy.deepcopy(report["data"])
    made_on = datetime.fromisoformat(report["sources"]["news"]["fetched_at"]).date()
    passed = datetime.now(timezone.utc).date() - made_on
    for name in ("news", "sentiment"):
        for headline in (data[name] or {}).get("headlines", []):
            if headline["date"]:  # moved forward by the days that passed, so "4 days old" stays "4 days old"
                headline["date"] = str(date.fromisoformat(headline["date"]) + timedelta(days=passed.days))
    return {name: {"ok": value is not None, "data": value} for name, value in data.items()}


def collect_facts(report, data):
    """Everything a summary may use, as a list of texts. The comparison is worked out again with today's rules."""
    facts = [f"{name.upper()}\n{DESCRIBE[name](item['data'])}" for name, item in data.items() if item["ok"]]
    facts.append("COMPARISON\n" + "\n".join(describe_signals(find_signals(data))))
    facts.append("WEAK POINTS OF THIS REPORT\n" + "\n".join(report["warnings"]))
    if report["headlines"]:
        facts.append("HEADLINES\n" + format_headlines(report["headlines"]))
    return facts


def apply_edits(output, edits):
    """Change the text. Each old part must be there exactly once, otherwise the saved report is a different one."""
    output = dict(output)
    for old, new in edits:
        places = [part for part, text in output.items() if old in text]
        if len(places) != 1 or output[places[0]].count(old) != 1:
            raise CaseError(f'"{old[:40]}..." is not there exactly once')
        output[places[0]] = output[places[0]].replace(old, new)
    return output


def find_by_code(report, data, output):
    """What our normal checks say about this text. None if they accept it."""
    job = make_job(report["company"], data, report["agents"], report["warnings"], find_signals(data))
    try:
        job.check(ManagerOutput(**output))
    except RuleBroken as error:
        return str(error)
    return None


def find_unsure(stock, saved):
    """The sentences that the person was unsure about. Their numbers must still fit the saved text."""
    person = stock.get("person")
    if not person:
        return []
    sentences = split_sentences(saved)
    if sorted(person["right"] + person["unsure"] + person["wrong"]) != list(range(1, len(sentences) + 1)):
        raise CaseError("the person's answers do not fit the sentences of the saved text")
    return [sentences[number - 1] for number in person["unsure"]]


def build_pair(stock, report):
    data = restore_data(report)
    facts = collect_facts(report, data)
    saved = report["manager"]["output"]
    other = "wrong" if stock["saved_text"] == "right" else "right"
    texts = ((stock["saved_text"], saved, True), (other, apply_edits(saved, stock["edits"]), False))
    unsure = find_unsure(stock, saved)
    cases = []
    for label, output, is_saved in texts:
        cases.append({
            "id": f"{stock['ticker']} {label}", "ticker": stock["ticker"], "company": report["company"],
            "half": stock["half"], "label": label, "kind": stock["kind"] if label == "wrong" else None,
            "is_saved_text": is_saved, "output": output, "facts": facts,
            "unsure": [sentence for sentence in unsure if sentence in split_sentences(output)],
            "found_by_code": find_by_code(report, data, output),
        })
    return cases


def split_sentences(output):
    return [sentence for text in output.values() for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())]


def make_sheet(cases):
    """The saved texts for a person to check. It does not show our own labels, so they cannot influence the answers."""
    parts = [SHEET_START]
    saved = [case for case in cases if case["is_saved_text"]]
    for case in sorted(saved, key=lambda case: (case["half"] != "test", case["ticker"])):
        sentences = "\n".join(f"{number}. {text}" for number, text in enumerate(split_sentences(case["output"]), 1))
        facts = "\n\n".join(case["facts"])
        parts.append(f"---\n\n## {case['company']}\n\n{sentences}\n\n**Wrong:** \n\n**Unsure:** \n\n"
                     f"Facts:\n\n```text\n{facts}\n```\n")
    return "\n".join(parts)


def main():
    sheet = OUTPUT / "check_me.md"
    if sheet.exists():  # it may already contain a person's answers
        sys.exit(f"[STOPPED] {sheet.name} already exists. Move it away first if you want to build the cases again.")
    cases = []
    for stock in load_list()["stocks"]:
        path = REPORTS_FOLDER / f"{stock['ticker']}.json"
        if not path.exists():
            sys.exit(f"[FAILED] {path.name} is missing. These cases need the reports of 2026-12-20.")
        try:
            cases += build_pair(stock, json.loads(path.read_text()))
        except CaseError as error:
            sys.exit(f"[FAILED] {stock['ticker']}: {error}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "cases.json").write_text(json.dumps(cases, indent=2, ensure_ascii=False))
    sheet.write_text(make_sheet(cases))
    for case in cases:
        found = case["found_by_code"] or "accepts it"
        print(f"  {case['half']:4} {case['id']:19} {case['kind'] or '':11} our code: {found}")
    print(f"Saved {len(cases)} cases and {sheet.name} to data/grader/")


if __name__ == "__main__":
    main()
