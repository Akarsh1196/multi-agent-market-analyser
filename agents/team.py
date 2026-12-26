"""Run the five specialist agents for one stock. If one fails, the others still finish."""

from concurrent.futures import ThreadPoolExecutor, as_completed

from agents import fundamentals_agent, news_agent, risk_agent, sentiment_agent, technical_agent
from agents.runner import make_failure
from analysis.fundamentals import get_analysis
from analysis.periods import OLD_PRICE_DAYS, OLD_QUARTER_DAYS
from analysis.risk import find_market, get_risk
from analysis.sentiment import get_sentiment
from analysis.signals import ENOUGH_HEADLINES
from analysis.technical import get_technical
from tools.fundamentals import get_fundamentals
from tools.news import OLD_NEWS_DAYS, days_since, get_news, newest_age_days
from tools.prices import get_prices

# The order used in the report.
RUNNERS = {
    "technical": technical_agent.run_technical_agent,
    "fundamentals": fundamentals_agent.run_fundamentals_agent,
    "risk": risk_agent.run_risk_agent,
    "news": news_agent.run_news_agent,
    "sentiment": sentiment_agent.run_sentiment_agent,
}


def collect_data(ticker, company):
    """Fetch and calculate everything first. No LLM is used here."""
    prices = get_prices(ticker)
    market_ticker, market_name = find_market(ticker) or (None, None)
    market = get_prices(market_ticker) if market_ticker else None
    return analyse(ticker, company, prices, market, market_name, get_fundamentals(ticker), get_news(ticker, company))


def analyse(ticker, company, prices, market, market_name, fundamentals, news):
    """All calculations on fetched data. The public demo uses them too, with its made-up companies."""
    return {
        "technical": get_technical(prices),
        "fundamentals": get_analysis(fundamentals),
        "risk": get_risk(prices, market, market_name),
        "news": news,
        "sentiment": get_sentiment(news, ticker, company),
    }


def run_one(name, company, data, budget):
    try:
        return RUNNERS[name](company, data, budget.llm(name))
    except Exception as error:  # one broken agent must not stop the report
        return make_failure(name, f"agent failed ({type(error).__name__})")


def in_order(results):
    """Agents finish in a random order. The report always uses the same one."""
    return {name: results[name] for name in RUNNERS}


def run_team(company, data, budget, on_done=None):
    """Run all agents at the same time. Returns {agent name: result}.

    on_done(result) is called as soon as each agent finishes, so progress can be shown.
    """
    results = {}
    with ThreadPoolExecutor(len(RUNNERS)) as pool:
        jobs = [pool.submit(run_one, name, company, data[name], budget) for name in RUNNERS]
        for job in as_completed(jobs):
            result = job.result()
            results[result["agent"]] = result
            if on_done:
                on_done(result)
    return in_order(results)


def _find_old_figures(data):
    """Warnings about old prices and company numbers. The LLM cannot notice this, because it does not know the date."""
    warnings = []
    last_date = next((data[name]["data"]["last_date"] for name in ("technical", "risk") if data[name]["ok"]), None)
    if last_date and (days := days_since(last_date)) > OLD_PRICE_DAYS:
        warnings.append(f"The prices are not recent: the last one is from {last_date}, {days} days ago.")
    if data["fundamentals"]["ok"]:
        quarter = data["fundamentals"]["data"]["latest_quarter"]
        if not quarter:
            warnings.append("The company numbers have no date, so they may be old.")
        elif (days := days_since(quarter)) > OLD_QUARTER_DAYS:
            warnings.append(f"The company numbers are not recent: the last quarter ended on {quarter}, {days} days ago.")
    return warnings


def find_warnings(data, results):
    """Weak points of this report. Python writes them, so the LLM cannot leave them out."""
    warnings = [
        f"The {name.capitalize()} agent could not run: {result['error']}"
        for name, result in results.items() if not result["ok"]
    ]
    warnings += _find_old_figures(data)
    if data["news"]["ok"]:
        days = newest_age_days(data["news"]["data"]["headlines"])
        if days is None or days > OLD_NEWS_DAYS:
            age = "has no date" if days is None else f"is {days} days old"
            warnings.append(f"The news is not recent: the newest headline {age}.")
    if data["sentiment"]["ok"]:
        headlines = data["sentiment"]["data"]["headlines"]
        days = newest_age_days(headlines)
        old = f", and the newest of them is {days} days old" if days and days > OLD_NEWS_DAYS else ""
        only = "only " if len(headlines) < ENOUGH_HEADLINES else ""
        warnings.append(f"The mood comes from {only}{len(headlines)} headlines{old}. FinBERT can label them wrongly.")
    if data["fundamentals"]["ok"]:
        warnings.append("The company numbers come from one source and were not checked against a second one.")
    return warnings
