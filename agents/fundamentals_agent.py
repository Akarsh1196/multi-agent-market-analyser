"""Fundamentals agent: explains numbers that analysis/fundamentals.py already calculated."""

import re

from agents.facts import MISSING, change, check_figures, money, show
from agents.runner import RuleBroken, make_failure, run_agent
from agents.schemas import FundamentalsOutput

NAME = "fundamentals"
ROLE = "Company analyst"
GOAL = "Explain the numbers of a company's business to someone who is new to investing"

# Calling a price high or low needs something to compare it with, and we have nothing.
PRICE_OPINION = re.compile(
    r"\b(cheap|expensive|overvalued|undervalued|overpriced|underpriced|bargain|attractive|premium"
    r"|(?:high|low) (?:price-to-book|p/e|valuation))\b", re.IGNORECASE)
SAME_PRICE = ". Both figures use the same share price"
EVERY_YEAR = re.compile(r"\b(consistent|consistently|steady|steadily)\b", re.IGNORECASE)

TASK = """Explain these facts about {company}:

{facts}

Write five short parts of 1 to 4 sentences each:
- overview: what the numbers say together about the business, good and bad, in words. Do not just repeat them
- valuation: how the share price compares with profit and net assets
- growth: how revenue and profit changed. Say which period each figure covers, and name every year without a rise
- debt: debt compared with cash and equity
- margins: how much of its revenue the company keeps, and its return on equity

Rules:
- Do not call the share or any ratio cheap, expensive, high, low or a premium. There is nothing here to compare it with.
- Do not call growth consistent or steady if the facts show a year without a rise.
- Do not call margins stable or improving. The facts only give one period.
- Missing data says nothing about the company. It only means that our source does not have it.
- Do not give reasons for a change, or compare with other companies. The facts do not contain them.
- Use the explanations of the terms that are given in the facts. Do not add your own meaning, also not in the overview.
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
    if values["latest"] < 0:
        return f"{text}, which is a loss"
    text += f". This is {change(values['one_year'], 'the year before')}"
    if values["per_year"] is not None:
        text += f". Over {values['years']} years it was on average {change(values['per_year'], 'the previous year')}"
    if values["compared"] > 1:
        rises = values["compared"] - len(values["no_rise"])
        text += f". It rose in {rises} of the last {values['compared']} years"
        if values["no_rise"]:
            text += f", but not in the year to {' and the year to '.join(values['no_rise'])}"
    return text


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
        f"Debt-to-equity, the debt for every 1 of the owners' money in the company: {show(facts['debt_to_equity'])}",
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


def check_words(output, data):
    """Reject opinions about the price, and answers that hide a year without a rise."""
    text = " ".join(output.model_dump().values())
    # Only words from our own lists are repeated, so this cannot carry injected text.
    if found := PRICE_OPINION.search(text):
        raise RuleBroken(f'do not say "{found[0].lower()}", there is nothing to compare the price with')
    no_rise = data["revenue"]["no_rise"] + data["net_income"]["no_rise"]
    if no_rise and (found := EVERY_YEAR.search(text)):
        raise RuleBroken(f'do not say "{found[0].lower()}", the facts show a year without a rise')
    for day in no_rise:
        if day[:4] not in text:
            raise RuleBroken(f"it did not mention that the year to {day} had no rise")


def run_fundamentals_agent(company, analysis, llm):
    """analysis is the result of analysis.fundamentals.get_analysis()."""
    if not analysis["ok"]:
        return make_failure(NAME, analysis["error"])
    facts = describe_facts(analysis["data"])
    task = TASK.format(company=company, facts=facts)

    def check(output):
        check_figures(output, facts)
        check_words(output, analysis["data"])

    return run_agent(NAME, ROLE, GOAL, task, FundamentalsOutput, llm, check)
