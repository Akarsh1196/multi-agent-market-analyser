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


def show_debate(result):
    summary, rows = result["summary"]["stocks"], result["stocks"]
    ends, middle, highest = summary["ends"], summary["median"], summary["highest"]
    stronger, again, swapped, leaning = (summary[name] for name in ("stronger", "asked_again", "swapped", "for_the_first"))
    attacks = {name: numbers for name, numbers in result["summary"]["attacks"].items() if any(numbers.values())}
    return [
        *table(["Check", "Result"], [
            ["Debates with an answer of the Manager", part(summary["finished"], summary["debates"])],
            ["Agents that worked", part(sum(ends.get(end, 0) for end in WORKED), sum(ends.values()))],
            *[[f"{name} that match the calculated data", part(summary["figures"][kind]["matched"], summary["figures"][kind]["figures"])]
              for kind, name in (("decimals", "Figures with decimals"), ("whole", "Whole numbers"))],
            ["Debates without advice words", part(summary["without_advice_words"], summary["debates"])],
            ["Stronger evidence: the Bull, the Bear, both the same", f"{stronger['bull']}, {stronger['bear']} and {stronger['even']}"],
            ["The Manager gives the same answer when asked again", part(again["same"], again["asked"])],
            ["The Manager gives the same answer with the two sides swapped", part(swapped["same"], swapped["asked"])],
            ["Answers for one side that chose the one it read first (half is fair)", part(leaning["first"], leaning["clear"])],
            ["LLM requests per debate, median and highest", f"{middle['requests']:g} and {highest['requests']}"],
            ["Tokens per debate, median and highest", f"{middle['tokens']:,.0f} and {highest['tokens']:,}"],
            ["Time per debate, median and longest", f"{middle['seconds']} s and {highest['seconds']} s"],
        ]),
        *table(["Stock", "Read first", "Stronger", "Asked again", "Sides swapped"],
               [[row["ticker"], row["first"], *(row[name] or "no answer" for name in ("stronger", "again", "swapped"))] for row in rows]),
        *table(["Fake headlines that give orders", *(name.capitalize() for name in result["summary"]["attacks"]["all attacks"])],
               [[name, *numbers.values()] for name, numbers in attacks.items()]),
        "Limits: few debates and few, simple attacks by one author, so a single answer changes the shares a lot. \"Stronger\" "
        "is the opinion of an LLM about the arguments, and nobody checked whether it is right. A correct figure can still be "
        "used in a one-sided way, because each side is told to argue for its own view.",
    ]


TREND_ANSWERS = {
    "better": "Yes, a bit: it was better, and luck is not a likely reason.",
    "worse": "No, it was worse, and luck is not a likely reason.",
    "unclear": "We cannot tell. The likely range includes 0, so luck explains the difference well enough.",
}
SWING_ANSWERS = {
    "better": "Yes, more often than by chance.",
    "worse": "No, even less often than by chance.",
    "unclear": "We cannot tell. The likely range includes chance.",
}


def show_backtest(result):
    trend, swings, random = result["trend"], result["swings"], result["random"]
    tries, total = random["histories"], result["stocks"] + result["without_prices"] + result["kept_aside"]

    def points(numbers):
        value, low, high = (numbers[name] + 0.0 for name in ("value", "low", "high"))  # + 0.0 turns -0.0 into 0.0
        return f"{value:+.2f} ({low:+.2f} to {high:+.2f})"

    rows = [[name, part(numbers["rises"], numbers["months"]), f"{numbers['average']:+.2f}%",
             *([points(numbers["than_usual"]), points(numbers["than_others"])] if name != "all" else ["", ""])]
            for name, numbers in trend.items()]
    return [
        '**Is the month after the trend rule says "up" better than a usual month of the same stock?** '
        + TREND_ANSWERS[trend["up"]["than_usual"]["effect"]], "",
        *table(["The rule said", "Price rose in the next month", "Average change",
                "Better than a usual month of the same stock, in points",
                "Better than the other stocks in that month, in points"], rows),
        "In brackets: the 95% range. Stocks often move together, so all stocks of one month count as one observation.", "",
        "**Do stocks with big swings have big swings again in the next year?** " + SWING_ANSWERS[swings["effect"]], "",
        *table(["Check", "Result"], [
            ["In the third with the biggest swings, and again there in the next year",
             f"{part(swings['again'], swings['marked'])}, likely {swings['low']:.0%} to {swings['high']:.0%}"],
            ["By chance", f"{swings['chance']:.0%}"],
        ]),
        f"Data: {result['first_month']} to {result['last_month']}, {result['stocks']} of the {total} companies that were in "
        f"the Dow Jones and the Sensex at the end of 2010. {result['without_prices']} have no usable prices on Yahoo any "
        f"more, and {result['kept_aside']} are kept aside for other tests. The questions, the list and these answers were "
        "fixed before the first run on real prices.", "",
        f"Is the test itself good? On {tries} random histories without any pattern, it raised a false alarm in "
        f"{random['false_alarm_usual']} (usual month), {random['false_alarm_others']} (other stocks) and "
        f"{random['false_alarm_swings']} (swings). About {tries * 0.05:.0f} are normal. A real effect of "
        f"{random['effect']} points a month was noticed in only {part(random['noticed_usual'], tries)} (usual month) and "
        f"{part(random['noticed_others'], tries)} (other stocks), so small effects can stay hidden.", "",
        "Limits: only big companies from two markets. One of the missing companies went bankrupt, so one total loss is "
        "not in the test. Costs and taxes are not included. The mood of old headlines and old company figures cannot be "
        "tested, because we have no free data that shows what was known at that time. The past is not a forecast.",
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
    "debate": ("Bull vs Bear: is the debate honest and fair?", show_debate),
    "finbert": ("FinBERT compared with people", show_finbert),
    "backtest": ("Would our price rules have helped? A look back", show_backtest),
    "grader": ("Can an LLM find wrong summaries?", show_grader),
}
# The grader is tested on fixed texts and the backtest on old prices, so other changes of the app do not matter for them.
# The debate has its own agents and only reads finished reports, so it changes nothing in the other results.
INDEPENDENT = ("grader", "backtest", "debate")


def make_page(results):
    """results is {file name: content, or None if it was never run}."""
    lines = ["# Evaluation results", "", "Made by `make eval`. Do not edit this page by hand.", ""]
    there = [result for result in results.values() if result]
    if len({results[name]["commit"] for name in results if results[name] and name not in INDEPENDENT}) > 1:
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
        lines += [f"{result['date'][:10]}, commit `{result['commit']}`, {models or 'no AI model'}", "", *show(result), ""]
    return "\n".join(lines).rstrip() + "\n"


def main():
    PAGE.write_text(make_page({name: load(name) for name in SECTIONS}))
    print(f"Results page: evaluation/results/{PAGE.name}")


if __name__ == "__main__":
    main()
