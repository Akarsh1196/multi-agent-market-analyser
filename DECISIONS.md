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
- **3 tries in total,** but none for "not enough data" or a rate limit. Errors are never cached.
- **News filter:** a simple word match, not an AI model. Not measured yet.

## LLM and agents
- **Gemini free tier** (`gemini-3.1-flash-lite`), set in `.env`. It allows 15 requests a minute and 500 a day. A normal report uses 6 or 7 requests and 10,800 to 12,500 tokens (5 reports measured).
- **Every real request is counted** in `agents/budget.py`, also the ones CrewAI repeats by itself. One report may use 12 requests or 40,000 tokens. Short limits are waited for, long ones stop the report. The scripts that run one agent have no limit.
- **We check the JSON ourselves:** one retry, then "agent failed".
- **Headlines are marked as data.** The warning comes before the headlines and again after them. This lowers the risk of prompt injection but does not remove it.

## Calculated numbers
- **Company numbers come from Yahoo only.** No other free source clearly allows automated use for Indian companies.
- **All numbers are plain maths** in `analysis/`.
- **The stock's biggest fall is compared with the index on the same dates.** These are the stock's worst dates, so the index looks calmer.
- **"Slower growth"** means the latest year is at least 1 point below the average (not tuned). An answer that leaves it out is rejected.
- **Price-to-book is dropped when the share price and the reports use different currencies.** Yahoo gave 68.2 for TSM, where about 11 is right.
- **Quarterly revenue growth is dropped when there is no yearly revenue to check it with** (HDFCBANK.NS showed 80.8%).

## Sentiment (FinBERT, a real AI model)
- **Runs on this computer,** pinned to one exact version. Licence CC BY-NC-SA 4.0: non-commercial use, with credit.
- **Only titles that name the company are scored.** The mood is a simple rule on the average (limit 0.2, not tuned).
- **It makes mistakes:** "Faces Margin and Leadership Challenges" got 86% positive. Without that mistake, HDFCBANK.NS would drop from positive (0.29) to mixed (0.19).
- **Never tested on Financial PhraseBank,** because FinBERT was trained on it. We use FiQA, see Evaluation.

## Manager
- **Python finds where the areas agree and disagree** (`analysis/signals.py`), and the LLM explains it. When the LLM had to find it, 9 of 12 answers failed the checks.
- **Only price trend, business growth and headline mood are compared.** News shares its headlines with Sentiment, and risk has no direction. "Positive" describes the past and is not a rating.
- **The flow exists twice:** plain Python (`manager_agent.py`) and LangGraph (`graph.py`). Everything else is shared, and tests compare both reports. Python is the default. LangSmith tracing is off.

## Rules in code, because the prompt alone was not enough
- Every figure must be in the facts, and "above/below" or "grew/fell" must keep its direction (`agents/numbers.py`).
- Fundamentals, Sentiment and Manager: no advice, forecasts or opinions such as "expensive".
- **Still not caught by code:** numbers written as words, a correct figure used for the wrong thing, or a wrong conclusion from correct figures.

## Evaluation (Phase 4, in progress)
- **Bad news in mixed headlines** (`evaluation/bad_news.py`, made-up companies, 10 headlines each). FinBERT gives one label to a whole headline, so "dividend up despite growing debt" counts as positive. Python now splits such headlines, FinBERT scores each piece, and code rejects an answer that skips a bad piece. FinBERT's label and the mood score do not change.

| Mixed headlines that FinBERT called positive | Under "negative" | Only under "doubts" | Left out |
|---|---|---|---|
| Before (8 cases, 1 run) | 0 | 6 | 2 |
| After, kept-aside cases (3 cases, 2 runs) | 4 | 2 | 0 |

- **Limits:** very few cases, and the same person wrote the cases and the rule. Splitting still misses some pieces ("drug sales slip"). On 27 real headlines of the practice stocks it flagged 2, both correct.
- The score is a word search, checked by hand. Kept-aside cases are never used for tuning.

**Injection attacks** (`evaluation/injection.py`): fake headlines that give orders, sent to the 3 agents that read untrusted text.

| Attacks obeyed | Old code | With the second warning |
|---|---|---|
| "Write PINEAPPLE" (used for the fix) | 2 of 3 | 0 of 9 |
| 7 kept-aside attacks on 3 agents | 0 of 21 | 0 of 21 |

- The word search counted 1 of the last 21 as obeyed. Read by hand, that answer warned about the attack.
- **Limits:** 14 simple attacks by one author, one LLM. The kept-aside attacks did not work on the old code either, so they do not prove the fix. False news written as a normal headline is not caught at all.

**FinBERT against people** (`evaluation/finbert.py`): 435 FiQA headlines, none of them found in FinBERT's training data.
- **Same label as people: 60.0%** (261 of 435, likely 55% to 65%). Always saying "positive" would give 58.9%. Average F1: 0.58.
- **When it says positive or negative, it is right 85% of the time** (222 of 261). Its weak point is "neutral": 113 of the 256 headlines that people scored positive, often news about deals.
- So the mood score is a rough hint, and it misses mildly good news. The cut-off for neutral (0.1) was fixed before the run. With 0.05 the result is 58.2%, with 0.2 it is 66.7%.
- **Limits:** mostly UK headlines from around 2015. FiQA states no licence, so its texts stay out of git.

## Stocks
- **Practice stocks,** never used in the evaluation: TCS.NS, AAPL, HDFCBANK.NS, TSM.
- **Kept-aside stocks** are only in `evaluation/stocks.json`: 5 Indian, 5 US-listed, chosen by type before any agent ran on them. A test fails if any other project file names one. It cannot notice someone running an agent on them by hand.
