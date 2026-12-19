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
- **Gemini free tier** (`gemini-3.1-flash-lite`), set in `.env`. It allows 15 requests per minute. One report uses 6 calls, or up to 12 with retries, so Phase 4 needs a limit.
- **CrewAI telemetry and tracing are off.**
- **We check the JSON ourselves:** one retry, then "agent failed", with a 90 second limit. An extra comma at the end is accepted.
- **Headlines are marked as data.** This lowers the risk of prompt injection but does not remove it. Block rate: planned for Phase 4.

## Calculated numbers
- **Company numbers come from one source only** (Yahoo). No free source that clearly allows automated use was found for Indian companies.
- **All numbers are plain maths** in `analysis/`. Trend, support and resistance are simple rules, not AI.
- **Beta** uses about one year of daily returns against the Nifty 50 (`.NS`), Sensex (`.BO`) or S&P 500 (US).
- **Price-to-book is dropped when the share price and the reports use different currencies.** Yahoo gave 68.2 for TSM, where about 11 is right.
- **Latest-quarter revenue growth is dropped when Yahoo has no yearly revenue to check it with** (HDFCBANK.NS showed 80.8%).

## Sentiment (FinBERT, a real AI model)
- **Runs on this computer,** pinned to one exact version. Licence CC BY-NC-SA 4.0: non-commercial use, with credit.
- **Only titles that name the company are scored.** The overall mood is a simple rule on the average score (limit 0.2, not tuned).
- **It makes mistakes:** "Faces Margin and Leadership Challenges" got 86% positive. Without that mistake, HDFCBANK.NS would drop from positive (0.29) to mixed (0.19). The LLM may question a label but never changes a score.
- **Do not test it on Financial PhraseBank.** FinBERT was trained on it, so the result would look too good. Use FiQA in Phase 4, after checking for overlap.

## Manager
- **Python finds where the areas agree and disagree** (`analysis/signals.py`), and the LLM explains it. When the LLM had to find it with numbered facts, 9 of 12 answers failed the checks, and it invented links such as "debt" and "supply deals".
- **Only price trend, business growth and headline mood are compared.** News uses the same headlines as Sentiment, and risk has a size, not a direction. "Positive" describes the past. It is not a rating.
- **Python writes the warnings and the disclaimer,** so the LLM cannot leave them out. If an agent fails, the report names it and continues.

## Rules in code, because the prompt alone was not enough
- Every figure must be in the facts, and "above/below" or "grew/fell" must keep its direction (`agents/numbers.py`).
- Fundamentals, Sentiment and Manager: no advice, forecasts or opinions such as "expensive". Fundamentals must name a year without a rise.
- **Still not caught by code:** numbers written as words, a correct figure used for the wrong thing, or a wrong conclusion from correct figures. Found by reading: a "Lagging" headline used for a positive theme, and evidence called weak where Python did not.
- These checks were tried on a few practice stocks only. Real measurement on unseen stocks is planned for Phase 4.

## Practice stocks: never use these in the evaluation set
TCS.NS, AAPL, HDFCBANK.NS, TSM
