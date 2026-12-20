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
    figures, slower, losses = [], [], []
    if result["ok"]:
        data = result["data"]
        figures = [
            data["quarter_revenue_growth"], data["quarter_eps_growth"],
            data["revenue"]["one_year"], data["net_income"]["one_year"],
        ]
        # Growth from or to a loss has no useful percentage, so a loss must be counted by itself.
        losses = [period for period, is_loss in (
            ("the last full year", (data["net_income"]["latest"] or 0) < 0), ("the last 12 months", data["made_loss"]),
        ) if is_loss]
        slower = [name for name, key in (("revenue", "revenue"), ("profit", "net_income")) if data[key]["pace"] == "slower"]
    known = [figure for figure in figures if figure is not None]
    rises = sum(figure > 0 for figure in known)
    direction = None
    if known or losses:
        direction = "negative" if rises == 0 else "positive" if rises == len(known) and not losses else "mixed"
    detail = f"{rises} of {len(known)} revenue and profit figures rose in the latest quarter and last full year"
    if losses:
        detail += f", and the company made a loss in {' and in '.join(losses)}"
    if slower:
        detail += f", but the yearly rise in {' and '.join(slower)} was slower than average"
    return _signal("business growth", "fundamentals", direction, detail)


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
