# Decisions
Short notes on why things are the way they are. Keep this under one page.

## Data sources (terms checked 2026-12-20)
| Source | Used? | Why |
|---|---|---|
| Yahoo via yfinance | Yes | Works without a key. yfinance says Yahoo's API is for personal use only, so **review this before the public demo (Phase 8)**. |
| Google News RSS | No | Feed allows only personal, non-commercial use in a feed reader. |
| Economic Times RSS | No | Terms forbid using the content with AI systems without a licence. |
| Moneycontrol RSS | No | Terms forbid automated access and AI use. The feed tested was also from 2024. |
| Finnhub news | No | North American companies only, and no sharing of results without approval. |

## Data tools
- **yfinance errors are switched on** (`tools/yahoo.py`). By default it hides them, so "no internet" looked like "no such stock".
- **Retries:** 3 tries in total. No retry for "not enough data" or a rate limit, because it would not help.
- **Cache:** prices 15 minutes, news 30 minutes, fundamentals and company profile 1 day. Errors are never cached.
- **Only company stocks** are accepted. Indexes and funds have no fundamentals to analyse.
- **Prices are adjusted** for splits and dividends, so old prices differ from what was shown on that day.

## News relevance filter
- A simple word match on the ticker symbol or the first two words of the company name. It is not an AI model.
- It is strict on purpose: it removes unrelated stories but can miss useful ones. Example: it dropped a story about the Tata Group chairman for TCS.NS. Its accuracy has not been measured yet.

## LLM and agents
- **Gemini free tier** (`gemini-3.1-flash-lite`) for now, to keep the cost at zero. The model is one setting in `.env`. Review it if the limits slow us down or the quality is too low.
- **CrewAI telemetry and tracing are off** (`agents/__init__.py`), so no usage data goes to CrewAI.
- **We check the JSON ourselves** (`agents/runner.py`): one retry, then "agent failed". This caps it at 2 answers per agent. CrewAI may repeat a call that hits a rate limit, so there is also a 90 second limit.
- **Headlines are marked as data** with a random marker. This lowers the risk of prompt injection but does not remove it. The block rate is not measured yet (planned for Phase 4).
- **Known limit of the News agent:** in a check by hand of 3 summaries (one per practice stock, 2026-12-20), no figure was invented, but one used a "Lagging" headline to support a positive theme. This sample is too small to give an accuracy number. Proper measurement is planned for Phase 4.

## Technical agent
- **All numbers are plain maths** (`analysis/technical.py`). Trend is a simple rule (price, 50-day and 200-day average in order). Support and resistance are only the lowest and highest price in 60 trading days.
- **Figures are checked in code** (`agents/numbers.py`): each must be in the facts, and "X% above/below" must keep its direction. Prompt wording alone was not enough: 1 of 9 live answers still turned a percentage around.
- **After adding the check,** 9 of 9 live answers (3 practice stocks, 3 runs each, 2026-12-20) had correct support and resistance percentages. This is a small sample on stocks used while building. The check cannot see numbers written as words, or a correct number used for the wrong thing.

## Risk agent
- **All numbers are plain maths** (`analysis/risk.py`) on the last 252 daily returns, about one year. Yearly volatility is the daily figure times the square root of 252.
- **Market index for beta:** Nifty 50 for `.NS`, Sensex for `.BO`, S&P 500 for US stocks. Other exchanges get "not enough data" for beta.
- **Beta is not overall bumpiness.** One live answer mixed them up and called AAPL calmer than the market, with every figure correct. Python now states which one was more volatile, and 12 of 12 later answers agreed with it (3 practice stocks, 4 runs each, 2026-12-20, read by hand). No code check catches this kind of mistake yet.
- **Gemini free tier allows 15 requests per minute** for this model (from its own error message). Five agents with retries can use up to 10 per report, so Phase 4 needs a limit.

## Practice stocks: never use these in the evaluation set
TCS.NS, AAPL, HDFCBANK.NS
