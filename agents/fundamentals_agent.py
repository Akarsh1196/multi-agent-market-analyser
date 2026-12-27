"""Fundamentals agent: explains numbers that analysis/fundamentals.py already calculated."""

import re

from agents.facts import MISSING, all_text, change, check_figures, check_opinions, money, show
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import FundamentalsOutput

NAME = "fundamentals"
ROLE = "Company analyst"
GOAL = "Explain the numbers of a company's business to someone who is new to investing"

SAME_PRICE = ". Both figures use the same share price"
LOSS = re.compile(r"\b(loss|losses|lost)\b", re.IGNORECASE)
# "Almost no debt" is true for a small debt, so it is not a problem.
NO_DEBT = re.compile(
    r"(?<!almost )(?<!nearly )(?<!virtually )(?<!practically )(?<!next to )\b(?:(?:zero|no|without|without any) (?:total |outstanding )?debt(?!-| data| figure)|debt[- ]free|free of debt)\b",
    re.IGNORECASE)
# We never give these totals, so any sentence about them is invented. "Net assets" is part of price-to-book.
TOTALS = re.compile(
    r"\bliabilit(?:y|ies)\b|(?<!\bnet )\bassets\b|\bow(?:es more than \w+(?: \w+)? owns|ns less than \w+(?: \w+)? owes)\b",
    re.IGNORECASE)
EVERY_YEAR = re.compile(r"\b(consistent|consistently|steady|steadily)\b", re.IGNORECASE)

TASK = """Explain these facts about {company}:

{facts}

Write five short parts of 1 to 4 sentences each:
- overview: what the numbers say together about the business, good and bad, in words. Do not just repeat them
- valuation: how the share price compares with profit and net assets
- growth: how revenue and profit changed. Say which period each figure covers, and name every year without a rise.
  If the facts say growth was slower than the average, say so with the word "slower"
  If the facts show a loss, say so with the word "loss"
- debt: debt compared with cash and equity
- margins: how much of its revenue the company keeps, and its return on equity

Rules:
- Do not call the share or any ratio cheap, expensive, high, low or a premium. There is nothing here to compare it with.
- Do not call growth consistent or steady if the facts show a year without a rise.
- Do not call margins stable or improving. The facts only give one period.
- Missing data says nothing about the company. It only means that our source does not have it.
- Do not give reasons for a change, or compare with other companies. The facts do not contain them.
- Use the explanations of the terms that are given in the facts. Do not add your own meaning, also not in the overview.
- The facts do not give the total assets or liabilities. Do not write about them. Compare debt only with cash and equity.
- The P/E figures do not show what investors think or whether they disagree.
- If a fact says "not enough data" or "does not apply", say so. Do not guess."""


def _pe(value, made_loss):
    if value is None and made_loss:
        return "does not apply, because the company made a loss"
    return show(value)


def _compare_pe(facts):
    past, expected = facts["pe_trailing"], facts["pe_forward"]
    if past is None or expected is None:
        return ""
    if expected < past:
        return f". It is lower than the P/E on past profit only because analysts expect profit per share to rise{SAME_PRICE}"
    if expected > past:
        return f". It is higher than the P/E on past profit only because analysts expect profit per share to fall{SAME_PRICE}"
    return ""


def _year(name, values, currency):
    if values["latest"] is None:
        return f"{name} by year: {MISSING}"
    text = f"{name} in the year to {values['year_end']}: {money(values['latest'], currency)}"
    is_loss = values["latest"] < 0
    text += ", which is a loss" if is_loss else f". This is {change(values['one_year'], 'the year before')}"
    if values["per_year"] is not None:
        text += f". Over {values['years']} years it was on average {change(values['per_year'], 'the previous year')}"
    if values["compared"] > 1:
        rises = values["compared"] - len(values["no_rise"])
        rose = "The result was better than in the year before in" if is_loss else "It rose in"  # a loss can get smaller
        text += f". {rose} {rises} of the last {values['compared']} years"
        if values["no_rise"]:
            text += f", but not in the year to {' and the year to '.join(values['no_rise'])}"
    if values["pace"]:
        pace = "about the same as" if values["pace"] == "about the same" else f"{values['pace']} than"
        text += f". Growth in the latest year was {pace} the average over {values['years']} years"
    return text


def _ratio(value):
    """A very small debt must not look like no debt."""
    return "less than 0.01, which is small but not zero" if value is not None and 0 < value < 0.005 else show(value)


def _cash_and_debt(facts):
    gap = facts["cash_minus_debt"]
    if gap is None:
        return MISSING
    if gap == 0:
        return "they are equal"
    return f"{'cash' if gap > 0 else 'debt'} is larger by {money(abs(gap), facts['currency'])}"


def describe_facts(facts):
    """Turn the numbers into text for the LLM. The terms are explained here, so the LLM need not define them."""
    currency = facts["currency"]
    a_year_ago = "in the same quarter a year earlier"
    lines = [
        f"Latest company report covers the quarter to: {facts['latest_quarter'] or MISSING}",
        "",
        "Valuation",
        "P/E is the share price divided by the yearly profit per share",
        f"P/E on profit of the last 12 months: {_pe(facts['pe_trailing'], facts['made_loss'])}",
        f"P/E on profit that analysts expect (an estimate that can be wrong): {show(facts['pe_forward'])}{_compare_pe(facts)}",
        "Price-to-book is the share price divided by net assets per share (what the company owns minus what it owes): "
        f"{show(facts['price_to_book'])}",
        "",
        "Growth",
        f"Revenue in the latest quarter: {change(facts['quarter_revenue_growth'], a_year_ago)}",
        f"Profit per share in the latest quarter: {change(facts['quarter_eps_growth'], a_year_ago)}",
        _year("Revenue", facts["revenue"], currency),
        _year("Net profit", facts["net_income"], currency),
        "",
        "Debt",
        f"Total debt: {money(facts['total_debt'], currency)}",
        f"Total cash: {money(facts['total_cash'], currency)}",
        f"Cash compared with debt: {_cash_and_debt(facts)}",
        f"Debt-to-equity, the debt for every 1 of the owners' money in the company: {_ratio(facts['debt_to_equity'])}",
    ]
    if facts["is_financial"]:
        lines.append(
            "Important: this is a bank or other financial company. Borrowing is part of its normal business, "
            "so its debt cannot be judged like the debt of other companies"
        )
    return "\n".join(lines + [
        "",
        "Margins, over the last 12 months",
        f"Gross margin, the share of revenue left after direct costs: {show(facts['gross_margin'], '%')}",
        f"Operating margin, the share left after all running costs: {show(facts['operating_margin'], '%')}",
        f"Net margin, the share left as profit after everything, including tax: {show(facts['net_margin'], '%')}",
        "Return on equity, yearly profit compared with the owners' money in the company (it can be high because "
        f"profit is large, or because that money is small): {show(facts['return_on_equity'], '%')}",
    ])


def check_growth(output, data):
    """Reject answers that hide a year without a rise."""
    text = all_text(output.model_dump())
    no_rise = data["revenue"]["no_rise"] + data["net_income"]["no_rise"]
    if no_rise and (found := EVERY_YEAR.search(text)):
        raise RuleBroken(f'do not say "{found[0].lower()}", the facts show a year without a rise')
    for day in no_rise:
        if day[:4] not in text:
            raise RuleBroken(f"it did not mention that the year to {day} had no rise")


def check_pace(output, data):
    """Reject answers that hide a slowdown. Saying only "it rose" sounds better than the facts."""
    is_slower = "slower" in (data["revenue"]["pace"], data["net_income"]["pace"])
    if is_slower and "slow" not in all_text(output.model_dump()).lower():
        raise RuleBroken("it did not say that growth in the latest year was slower than the average")


def check_loss(output, data):
    """Reject answers that hide a loss."""
    made_loss = data["made_loss"] or (data["net_income"]["latest"] or 0) < 0
    if made_loss and not LOSS.search(all_text(output.model_dump())):
        raise RuleBroken('it did not say that the company made a loss. Use the word "loss"')


def check_debt(output, data):
    """Reject "no debt" for a company with a small debt."""
    if (data["total_debt"] or 0) > 0 and (found := NO_DEBT.search(all_text(output.model_dump()))):
        raise RuleBroken(f'do not say "{found[0].lower()}", the company has some debt')


def check_totals(output, source):
    """Reject claims such as "its liabilities exceed its assets". A word that the source itself uses is fine."""
    known = {match[0].lower() for match in TOTALS.finditer(source)}
    for match in TOTALS.finditer(all_text(output.model_dump())):
        if match[0].lower() not in known:
            raise RuleBroken("do not write about total assets or liabilities, the facts do not give them")


def check_company_facts(output, data):
    """Things that must not be hidden. The Manager uses these checks too."""
    check_pace(output, data)
    check_loss(output, data)
    check_debt(output, data)


def run_fundamentals_agent(company, analysis, llm):
    """analysis is the result of analysis.fundamentals.get_analysis()."""
    if not analysis["ok"]:
        return make_failure(NAME, analysis["error"])
    facts = describe_facts(analysis["data"])
    task = TASK.format(company=company, facts=facts)

    def check(output):
        check_figures(output, facts, company)
        check_opinions(output)
        check_growth(output, analysis["data"])
        check_company_facts(output, analysis["data"])
        check_totals(output, f"{company}\n{facts}")

    return run_agent(NAME, ROLE, GOAL, task, FundamentalsOutput, llm, check)
