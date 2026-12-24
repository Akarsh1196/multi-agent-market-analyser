"""How did the view of a stock change from one report to the next? Simple rules, no AI model.

A direction describes the past. A change is not a forecast either.
"""

from analysis.signals import find_signals

AREAS = {"price trend": "trend", "business growth": "growth", "headline mood": "mood"}


def make_view(report):
    """The few things that we remember of a finished report. Returns None if no area had enough data."""
    data = report["data"]
    signals = {AREAS[signal["area"]]: signal
               for signal in find_signals({name: {"ok": item is not None, "data": item} for name, item in data.items()})}
    if not any(signal["direction"] for signal in signals.values()):
        return None
    technical, fundamentals, risk, mood = (data[name] or {} for name in ("technical", "fundamentals", "risk", "sentiment"))
    return {
        **{name: signal["direction"] for name, signal in signals.items()},
        "mood_is_weak": signals["mood"]["weak"],
        "price": technical.get("close"),
        "price_date": technical.get("last_date"),
        "currency": technical.get("currency"),
        "rsi": technical.get("rsi"),
        "volatility": risk.get("volatility"),
        "pe": fundamentals.get("pe_trailing"),
        "mood_score": mood.get("average"),
    }


def find_changed(new, old):
    """The areas with another direction than before. Missing data is not a change."""
    return [area for area, name in AREAS.items() if new[name] and old[name] and new[name] != old[name]]


def describe_change(new, old):
    """What is different since the report before, as lines of text."""
    changed = find_changed(new, old)
    unknown = [area for area, name in AREAS.items() if not (new[name] and old[name])]
    same = [area for area in AREAS if area not in changed + unknown]
    lines = [f"{area.capitalize()} went from {old[AREAS[area]]} to {new[AREAS[area]]}" for area in changed]
    if same:
        lines.append(f"The same as before: {', '.join(same)}")
    if unknown:
        lines.append(f"Not enough data to compare: {', '.join(unknown)}")
    return lines
