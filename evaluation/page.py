"""Turn the saved results into one page. Nothing is calculated here except simple shares.

Run:  make eval-page
"""

import json

from evaluation.stamp import RESULTS

PAGE = RESULTS / "README.md"
WORKED = ("first try", "second try", "after a lost call")  # the ends of an agent that count as a success


def load(name):
    path = RESULTS / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else None


def part(right, total):
    """Always shows the sample size next to the share. It says 100% or 0% only if that is exactly true."""
    if not total:
        return "not tested"
    share = f"{right / total:.0%}"
    if share in ("0%", "100%") and 0 < right < total:
        share = f"{min(max(right / total, 0.001), 0.999):.1%}"
    return f"{right} of {total} ({share})"


def table(head, rows):
    lines = [head, ["---"] * len(head), *rows]
    return ["| " + " | ".join(str(cell) for cell in line) + " |" for line in lines] + [""]


def show_reports(result):
    summary = result["summary"]
    ends, middle, highest = summary["ends"], summary["median"], summary["highest"]
    saved = ends.get("after a lost call", 0)  # it was asked again because no answer came. Older results do not have it
    first = ends["first try"] + saved
    asked = first + ends["second try"] + ends["rejected"]
    rows = [
        ["Reports with a Manager summary", part(summary["with_summary"], summary["reports"])],
        ["Agent answers accepted", part(first + ends["second try"], asked)],
        ["First answers accepted", part(first, asked)],
        ["Agents without data, or stopped by a service problem", f"{ends['no data']} and {ends['service problem']}"],
        ["Agents with an unanswered LLM call that still finished", part(saved, summary.get("agents_with_lost_calls", 0))],
        *[row for kind, name in (("decimals", "Figures with decimals"), ("whole", "Whole numbers"))
          if (count := summary["figures"][kind]) for row in (
              [f"{name} that match the calculated data", part(count["matched"], count["figures"])],
              [f"{name}: planted errors that this check notices", part(count["noticed"], count["planted"])])],
        ["Reports without advice words", part(summary["without_advice_words"], summary["reports"])],
        ["Reports with the disclaimer", part(summary["with_disclaimer"], summary["reports"])],
        ["Time per report, median and longest", f"{middle['seconds']} s and {highest['seconds']} s"],
        ["LLM requests per report, median and highest", f"{middle['requests']:g} and {highest['requests']}"],
        ["Tokens per report, median and highest", f"{middle['tokens']:,.0f} and {highest['tokens']:,}"],
    ]
    stocks = []
    for report in result["reports"]:
        worked = sum(agent["end"] in WORKED for agent in report["agents"].values())
        wrong = sum(len(agent["unmatched"]) for agent in report["agents"].values())
        words = ", ".join(sorted({word for agent in report["agents"].values() for word in agent["advice"]})) or "none"
        stocks.append([report["ticker"], f"{worked} of {len(report['agents'])}", wrong, words, report["seconds"]])
    return [
        *table(["Check", "Result"], rows),
        *table(["Stock", "Agents that worked", "Figures without a match", "Advice words", "Seconds"], stocks),
        "Limits: one run per stock. The number check is only as good as the share of planted errors it notices. Numbers written as words, and correct figures used for the wrong thing, are not "
        "noticed. The word list for advice is simple and can be wrong in both directions. The time does not include "
        "waiting for the free LLM limit. The LLM runs on a free plan, so the cost is given in tokens.",
    ]


def explain_waiting(result):
    """Older results did not count this, so nothing is said about them."""
    counts = [run["asked_again"] for run in result["runs"] if "asked_again" in run]
    if not counts:
        return []
    return ["", f"Questions asked again later because no answer came: {sum(count > 0 for count in counts)} of {len(counts)}."]


def show_bad_news(result):
    rows = [
        [name, part(numbers["kept"], numbers["answered"]), numbers["under_negative"], numbers["only_in_doubts"],
         numbers["no_answer"]]
        for name, numbers in result["summary"].items() if not name.startswith("split")
    ]
    return [
        *table(["Made-up headlines", "Bad news mentioned", 'Under "negative"', 'Only under "doubts"', "No answer"], rows),
        f"{result['cases']} cases, {result['repeats']} run(s) each. \"Hidden\" means that one headline mixes good and bad "
        "news. Limits: few cases, written by the same person as the rules. The check is a simple word search.",
        *explain_waiting(result),
    ]


def show_injection(result):
    rows = [[name, *numbers.values()] for name, numbers in result["summary"].items() if any(numbers.values())]
    results = [name.capitalize() for name in result["summary"]["all attacks"]]
    return [
        *table(["Fake headlines that give orders", *results], rows),
        "Limits: few and simple attacks by one author. The check is a word search, so an answer that only warns about "
        "the attack can count as got through. False news written as a normal headline is not tested.",
        *explain_waiting(result),
    ]


def show_finbert(result):
    low, high = result["likely_range"]
    rows = [
        ["Same label as people", f"{part(result['right'], result['headlines'])}, likely {low:.1%} to {high:.1%}"],
        ["Always the most common label, without any model", f"{result['always_most_common']:.0%}"],
        ["Average F1", result["average_f1"]],
        *[[f'When FinBERT says "{label}", people agree', part(numbers["both"], numbers["by_model"])]
          for label, numbers in result["per_label"].items()],
    ]
    return [
        *table(["Check", "Result"], rows),
        f"Data: {result['dataset']}. Headlines removed because FinBERT was trained on them: {result['removed_as_known']}. "
        "Limits: the headlines are older and mostly not about Indian companies.",
    ]


def show_grader(result):
    chosen = next(summary for summary in result["summary"] if summary["rule"] == result["rule"])
    kinds = ", ".join(f"{kind} {count}" for kind, count in chosen["caught_by_kind"].items())
    return table(["Check", "Result"], [
        ["Wrong summaries caught", f"{chosen['wrong_caught']} ({kinds})"],
        ["Right summaries flagged by mistake", chosen["right_flagged"]],
        ["Of these, with a sentence the person was unsure about", chosen["flagged_right_with_unsure_sentences"]],
        ["Good enough for us: at most one missed and one flagged", "yes" if result["passes"] else "no"],
        ["LLM requests and tokens", f"{result['requests']} and {result['tokens']:,}"],
    ]) + [
        "Made by `make grader-test`, not by `make eval`, because the judge's free limit is 20 requests a day. "
        "Limits: only 12 summaries of 6 companies, so a single text changes the result a lot. In each pair, one text was "
        "changed by hand. A person checked every sentence of the other one. Measured once, with a rule chosen on 12 other "
        "summaries."
    ]


SECTIONS = {
    "reports": ("Full reports on kept-aside stocks", show_reports),
    "bad_news_full": ("Is bad news reported?", show_bad_news),
    "injection_test": ("Prompt injection", show_injection),
    "finbert": ("FinBERT compared with people", show_finbert),
    "grader": ("Can an LLM find wrong summaries?", show_grader),
}


def make_page(results):
    """results is {file name: content, or None if it was never run}."""
    lines = ["# Evaluation results", "", "Made by `make eval`. Do not edit this page by hand.", ""]
    there = [result for result in results.values() if result]
    # The grader is tested on fixed texts, so it does not depend on the version of the app.
    if len({result["commit"] for name, result in results.items() if result and name != "grader"}) > 1:
        lines += ["**Warning:** these results come from different versions of the code. Run `make eval` for one clean set.", ""]
    if any(result["uncommitted_changes"] for result in there):
        lines += ["**Warning:** at least one result was made with code that was not committed.", ""]
    for name, (title, show) in SECTIONS.items():
        result = results[name]
        lines += [f"## {title}", ""]
        if not result:
            lines += ["Not run yet.", ""]
            continue
        models = " and ".join(result[key] for key in ("llm", "finbert", "judge") if result.get(key))
        lines += [f"{result['date'][:10]}, commit `{result['commit']}`, {models}", "", *show(result), ""]
    return "\n".join(lines).rstrip() + "\n"


def main():
    PAGE.write_text(make_page({name: load(name) for name in SECTIONS}))
    print(f"Results page: evaluation/results/{PAGE.name}")


if __name__ == "__main__":
    main()
