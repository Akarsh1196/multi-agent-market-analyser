"""Company numbers worked out from tools/fundamentals.py. Plain maths, no AI model."""

from datetime import date


SAME_PACE = 1  # percentage points. A smaller gap between two growth figures counts as "about the same"


def growth(old, new, years=1):
    """Average yearly growth in percent. Growth from a loss or from zero has no useful meaning: None."""
    if old is None or new is None or old <= 0 or new <= 0:
        return None
    return ((new / old) ** (1 / years) - 1) * 100


def _years_between(first, last):
    return round((date.fromisoformat(last) - date.fromisoformat(first)).days / 365.25)


def yearly_changes(rows, name):
    """Latest yearly value, its growth in one year, the average growth, and which years had no rise."""
    known = [(row["year_end"], row[name]) for row in rows if row[name] is not None]
    result = {"year_end": None, "latest": None, "one_year": None, "per_year": None, "years": None, "pace": None, "compared": 0, "no_rise": []}
    if not known:
        return result
    last_day, latest = known[-1]
    result.update(year_end=last_day, latest=latest)
    if len(known) > 1 and _years_between(known[-2][0], last_day) == 1:  # a year may be missing in between
        result["one_year"] = growth(known[-2][1], latest)
    for (old_day, old), (new_day, new) in zip(known, known[1:]):
        if _years_between(old_day, new_day) == 1:
            result["compared"] += 1
            if new <= old:
                result["no_rise"].append(new_day)
    years = _years_between(known[0][0], last_day)
    if years > 1:
        result.update(per_year=growth(known[0][1], latest, years), years=years)
    result["pace"] = compare_pace(result["one_year"], result["per_year"])
    return result


def compare_pace(one_year, average):
    """Was the latest rise slower or faster than the average? None if there was no rise."""
    if one_year is None or average is None or one_year <= 0:
        return None
    if abs(one_year - average) < SAME_PACE:
        return "about the same"
    return "slower" if one_year < average else "faster"


def _percent(fraction):
    return None if fraction is None else fraction * 100


def _positive(value):
    return value if value is not None and value > 0 else None


def get_analysis(fundamentals):
    """fundamentals is the result of tools.fundamentals.get_fundamentals()."""
    if not fundamentals["ok"]:
        return fundamentals
    raw = fundamentals["data"]
    metrics = raw["metrics"]
    revenue = yearly_changes(raw["years"], "revenue")
    same_currency = raw["price_currency"] and raw["price_currency"] == raw["report_currency"]
    debt, cash = metrics["total_debt"], metrics["total_cash"]

    data = {
        "currency": raw["report_currency"],
        "latest_quarter": raw["latest_quarter"],
        "is_financial": raw["sector"] == "Financial Services",
        "made_loss": metrics["net_margin"] is not None and metrics["net_margin"] < 0,
        "pe_trailing": _positive(metrics["pe_trailing"]),
        "pe_forward": _positive(metrics["pe_forward"]),
        # Yahoo divides a price in one currency by a book value in another, which gives nonsense.
        "price_to_book": _positive(metrics["price_to_book"]) if same_currency else None,
        # Without any yearly revenue we cannot check this figure, and for HDFCBANK.NS it looked wrong.
        "quarter_revenue_growth": _percent(metrics["revenue_growth"]) if revenue["latest"] is not None else None,
        "quarter_eps_growth": _percent(metrics["earnings_growth"]),
        "revenue": revenue,
        "net_income": yearly_changes(raw["years"], "net_income"),
        "total_debt": debt,
        "total_cash": cash,
        "cash_minus_debt": None if debt is None or cash is None else cash - debt,
        "debt_to_equity": metrics["debt_to_equity"],
        "gross_margin": _percent(metrics["gross_margin"]),
        "operating_margin": _percent(metrics["operating_margin"]),
        "net_margin": _percent(metrics["net_margin"]),
        "return_on_equity": _percent(metrics["return_on_equity"]),
    }
    return {**fundamentals, "data": data}
