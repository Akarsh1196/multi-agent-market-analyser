# Decisions
Short notes on why things are the way they are. Keep this under one page.

## Data sources (terms checked 2026-12-20)
| Source | Used? | Why |
|---|---|---|
| Yahoo via yfinance | Yes | No key needed. Yahoo's API is for personal use only, so **review this before the public demo (Phase 8)**. |
| Google News RSS | No | Personal use in a feed reader only. |
| Economic Times, Moneycontrol RSS | No | Terms forbid AI use. |
| Finnhub news | No | North American companies only, no sharing without approval. |
| Screener.in, NSE website | No | Screener allows personal viewing only. NSE bans automated collection. |
| SEC EDGAR | Not yet | Official and free, US companies only. Apple's revenue and profit for 4 years matched Yahoo (8 of 8). |

## Data tools
- **yfinance errors are switched on.** By default "no internet" looked like "no such stock".
- **3 tries in total,** but no retry for "not enough data" or a rate limit.
- **Cache:** prices 15 minutes, news 30 minutes, company numbers 1 day. Errors are never cached.
- **Only company stocks** are accepted. Prices are adjusted for splits and dividends.
- **News filter:** a simple word match, not an AI model. It is strict, so it can miss useful stories. Not measured yet.

## LLM and agents
- **Gemini free tier** (`gemini-3.1-flash-lite`), set in `.env`. It allows 15 requests per minute. Five agents with retries can use 10 per report, so Phase 4 needs a limit.
- **CrewAI telemetry and tracing are off.**
- **We check the JSON ourselves:** one retry, then "agent failed", with a 90 second limit. An extra comma at the end is accepted, because it caused 6 of 10 HDFCBANK.NS answers to need a retry.
- **Headlines are marked as data.** This lowers the risk of prompt injection but does not remove it. Block rate: planned for Phase 4.

## Calculated numbers
- **Company numbers come from one source only** (Yahoo). No free source that clearly allows automated use was found for Indian companies.
- **All numbers are plain maths** in `analysis/`. Trend, support and resistance are simple rules, not AI.
- **Beta** uses about one year of daily returns against the Nifty 50 (`.NS`), Sensex (`.BO`) or S&P 500 (US).
- **Price-to-book is dropped when the share price and the reports use different currencies.** Yahoo gave 68.2 for TSM, where about 11 is right.
- **Latest-quarter revenue growth is dropped when Yahoo has no yearly revenue to check it with** (HDFCBANK.NS showed 80.8%).

## Rules in code, because the prompt alone was not enough
- Every figure must be in the facts, and "above/below" or "grew/fell" must keep its direction (`agents/numbers.py`).
- Fundamentals: no opinions such as "expensive", and a year without a rise must be named.
- **Still not caught by code:** numbers written as words, a correct figure used for the wrong thing, or a wrong conclusion from correct figures. Found by reading: the News agent used a "Lagging" headline for a positive theme, and the Risk agent called AAPL calmer than the market (fixed by adding a fact).
- These checks were tried on a few practice stocks only. Real measurement on unseen stocks is planned for Phase 4.

## Practice stocks: never use these in the evaluation set
TCS.NS, AAPL, HDFCBANK.NS, TSM
