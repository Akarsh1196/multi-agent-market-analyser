"""Find where the areas agree and disagree. Simple rules, no AI model.

Each area gets a direction: positive, negative, mixed, neutral, or None if there is not enough data.
A direction describes the past. It is not a rating and not a forecast.
"""

from tools.news import OLD_NEWS_DAYS, newest_age_days

ENOUGH_HEADLINES = 10
TRENDS = {"up": "positive", "down": "negative", "mixed": "mixed"}


def _signal(area, agent, direction, detail, weak=False):
    return {"area": area, "agent": agent, "direction": direction, "detail": detail, "weak": weak}


def _trend(result):
    trend = result["data"]["trend"] if result["ok"] else None
    return _signal("price trend", "technical", TRENDS.get(trend), f"the trend rule says {trend or 'nothing'}")


def _growth(result):
    """Every figure is named, because "3 of 3 figures rose" made the LLM say that a yearly loss was a rise in profit."""
    if not result["ok"]:
        return _signal("business growth", "fundamentals", None, "no growth figures")
    data = result["data"]
    revenue, profit = data["revenue"], data["net_income"]
    periods = {
        "latest quarter": {"revenue": data["quarter_revenue_growth"], "profit per share": data["quarter_eps_growth"]},
        "last full year": {"revenue": revenue["one_year"], "profit": profit["one_year"]},
    }
    # Growth from or to a loss has no useful percentage, so a loss is counted by itself.
    losses = {"last full year": (profit["latest"] or 0) < 0, "last 12 months": data["made_loss"]}
    good, parts = [], []
    for period in ("latest quarter", "last full year", "last 12 months"):
        known = {name: value > 0 for name, value in periods.get(period, {}).items() if value is not None}
        words = [f"{name} {'rose' if rose else 'did not rise'}" for name, rose in known.items()]
        good += known.values()
        if losses.get(period):
            good.append(False)
            words.append("a loss instead of a profit")
        if words:
            parts.append(f"{period}: {', '.join(words)}")
    slower = [name for name, values in (("revenue", revenue), ("profit", profit)) if values["pace"] == "slower"]
    if slower:
        parts.append(f"the yearly rise in {' and '.join(slower)} was slower than average")
    direction = None
    if good:
        direction = "positive" if all(good) else "mixed" if any(good) else "negative"
    return _signal("business growth", "fundamentals", direction, "; ".join(parts) or "no growth figures")


def _mood(result):
    if not result["ok"]:
        return _signal("headline mood", "sentiment", None, "no headlines were scored")
    data = result["data"]
    count, days = len(data["headlines"]), newest_age_days(data["headlines"])
    is_old = days is None or days > OLD_NEWS_DAYS
    age = "no dates" if days is None else f"the newest is {days} days old"
    return _signal(
        "headline mood", "sentiment", data["overall"], f"{count} headlines, {age}",
        weak=is_old or count < ENOUGH_HEADLINES,
    )


def find_signals(data):
    """data comes from agents.team.collect_data(). Risk is left out: swings have a size, not a direction."""
    return [_trend(data["technical"]), _growth(data["fundamentals"]), _mood(data["sentiment"])]


def compare_signals(signals):
    """Sort the areas into agree, disagree and unclear. Returns lists of area names."""
    by_direction = {"positive": [], "negative": []}
    unclear, missing = [], []
    for signal in signals:
        if signal["direction"] is None:
            missing.append(signal["area"])
        else:
            by_direction.get(signal["direction"], unclear).append(signal["area"])
    return {
        "agree": {name: areas for name, areas in by_direction.items() if len(areas) > 1},
        "disagree": by_direction if all(by_direction.values()) else {},
        "unclear": unclear,
        "missing": missing,
    }


def describe_signals(signals):
    """The directions and their comparison as lines of text, for the reader and for the Manager agent."""
    lines = [
        f"{signal['area'].capitalize()}: {signal['direction'] or 'not enough data'} ({signal['detail']})"
        f"{', weak evidence' if signal['weak'] else ''}"
        for signal in signals
    ]
    result = compare_signals(signals)
    agree = [f"{name} ({', '.join(areas)})" for name, areas in result["agree"].items()]
    disagree = [f"{name} ({', '.join(areas)})" for name, areas in result["disagree"].items()]
    lines.append(f"They agree: {'; '.join(agree) or 'no areas with the same clear direction'}")
    lines.append(f"They disagree: {' but '.join(disagree) or 'no areas with opposite directions'}")
    if result["unclear"]:
        lines.append(f"No clear direction: {', '.join(result['unclear'])}")
    return lines
