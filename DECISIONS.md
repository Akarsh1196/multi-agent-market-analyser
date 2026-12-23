# Decisions
Short notes on why things are the way they are. Keep this under one page. All results: `evaluation/results/README.md`.

## Data (terms checked 2026-12-20)
- **Yahoo (yfinance) is the only source.** Its API is for personal use, so **review this before the public demo (Phase 8)**.
- **Not used:** Google News RSS (feed readers only), Economic Times and Moneycontrol (no AI use), Finnhub (North America, no sharing), Screener.in (personal viewing), NSE website (no automated collection). SEC EDGAR is free and official, but US only.
- **3 tries in total,** but none for "not enough data" or a rate limit. Errors are never cached.
- **Dropped when they cannot be trusted:** price-to-book if share price and reports use different currencies, and quarterly revenue growth without yearly revenue to check it.

## Numbers
- **All numbers are plain maths** in `analysis/`. The LLM only explains them.
- **The stock's biggest fall is compared with the index on the same dates.** These are the stock's worst dates, so the index looks calmer.
- **"Slower growth"** means at least 1 point below the average (not tuned).
- **Old data gets a warning:** news after 14 days, prices after 7, company numbers after 270. Yahoo still gives numbers from 2021 for Future Retail.

## LLM and agents
- **Gemini free tier:** 15 requests a minute, 500 a day. One report may use 12 requests or 40,000 tokens. Short limits are waited for, long ones stop the report. A call without an answer after 15 seconds is sent once more, within the two calls of each agent. In 6 practice reports this saved 4 of 4 such agents.
- **Python finds where the areas agree** (`analysis/signals.py`). When the LLM had to find it, 9 of 12 answers failed.
- **The Manager exists twice:** plain Python (default) and LangGraph, with the same report.
- **Checked in code, because the prompt alone was not enough:** JSON structure, figures and their direction, advice words, slower growth, bad news inside mixed headlines, and claims about total assets or liabilities, which we never give. One retry, then "agent failed".
- **Not caught by code:** numbers written as words, a correct figure used for the wrong thing, most false sentences without a number, false news.

## Sentiment
- **FinBERT** runs on this computer, in one exact version. Licence CC BY-NC-SA 4.0: non-commercial, with credit.
- **Its mood score is only a hint.** It agreed with people on 60.0% of 435 FiQA headlines, and always saying "positive" gives 58.9%. It says "neutral" too often, but its positive and negative labels were right 85% of the time.
- **It gives one label to a whole headline,** so "dividend up despite growing debt" counts as positive. Python splits such headlines and names the bad part. Before this, 2 of 8 such answers left the bad news out and 6 named it only under "doubts".
- **A headline can be bad news for another company.** The agent blamed the wrong one in 3 of 4 answers, and in 4 of 5 with only an extra instruction. Now it must first write down who each labelled headline is about, and code checks that the text names that company: 0 of 4 wrong (small test, read by hand). The mood score still counts such headlines.

## Evaluation
- **Every test has a kept-aside half** that is never used for tuning. Practice stocks: TCS.NS, AAPL, HDFCBANK.NS, TSM. The kept-aside stocks are only in `evaluation/stocks.json`, and a test fails if another file names one.
- **Injection:** one attack worked on the old code (2 of 3 runs). A second warning after the headlines stopped it (0 of 9). The kept-aside attacks failed on the old code too, so they do not prove this fix.
- **FiQA states no licence,** so its texts stay out of git and we publish only our numbers.
- **`make eval` refuses uncommitted code,** so every result belongs to one exact version.
- **Test for an LLM grader:** 24 summaries, half of them wrong. A person checked the 6 pairs that measure it and caught 2 mistakes in the AI-written labels. Our code checks miss all 6 wrong summaries there.
- **LLM grader (built, not measured yet):** DeepEval's faithfulness check, but it gets our fact lines directly, because its own shortened list lost most of them. Flash-Lite as judge wrongly flagged 3 of 6 right practice texts, so the judge is a stronger model with a free limit of 20 requests a day.

## Found by reading the first full run (10 kept-aside stocks)
- **A loss was left out of "business growth",** so one Manager summary said that yearly profit grew. Now a loss counts against growth, every figure is named, and code rejects an answer that hides a loss. With a made-up loss-making company, 8 of 8 Manager answers were right, read by hand.
- **3 of the 4 rejected answers were our own mistakes:** a number inside the company's name (2), and a year that the facts did not contain (1). Both are fixed.
- **"Zero debt" was written for a small debt.** It is now shown as "less than 0.01", and code rejects "no debt" if there is some.
- **The second full run used ten new stocks,** of the same kinds and drawn at random. All 50 answers that arrived were accepted, and every figure matched. 7 more agents got no answer, because Google's server was too slow, so one report has no summary and the median time is 35 s instead of 9 s.
- **API limits:** 5 new reports an hour per internet address and 40 a day for everyone, because 40 reports use at most 480 of Gemini's 500 free requests. The same stock is reused for 30 minutes. Counted in memory, so a restart starts from zero.

## Website
- **The browser calls our API directly,** not through the website's server, because the request limits count per visitor.
- **Colours for good and bad always come with a word,** so colour-blind readers miss nothing. The disclaimer stays on the screen.
- **A report starts by itself only after a search on the site.** A shared link or a reload shows a button, because reports per day are limited.
- **Company search:** Yahoo finds the names, Python sorts them (NSE, BSE, US) and compares the spelling after a typing mistake. No AI. A guess is only offered and never opened by itself, because a report on the wrong company would cost LLM requests.
- **The look is adapted from two 21st.dev components** (Glassy Dashboard by @automateflows, Progress Metric Card by @makviesainte), without GSAP, Recharts or a photo: CSS and a drawn background keep the pages fast.
- **Figures stay visible if an agent's text was rejected,** because Python calculated them. The credit under the chart is asked for by its licence.
- **CSS does the simple animations.** The Motion library only moves the tabs and is loaded while the agents work, so it never slows the page down.
