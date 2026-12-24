# Decisions
Why things are the way they are, on one page. All results: `evaluation/results/README.md`.

## Data (terms checked 2026-12-20)
- **Yahoo (yfinance) is the only source.** Its API is for personal use, so **review this before the public demo (Phase 8)**.
- **Not used because of their terms:** Google News RSS, Economic Times, Moneycontrol, Finnhub, Screener.in, NSE website. SEC EDGAR is free and official, but US only.
- **Left out if we cannot trust it:** price-to-book when price and reports use different currencies, and quarterly growth without yearly revenue to check it.
- **3 tries for each source,** but none after a rate limit. Errors are never cached.
- **Old data gets a warning:** news after 14 days, prices after 7, company numbers after 270. Yahoo still gives numbers from 2021 for Future Retail.

## Numbers and LLM
- **All numbers are plain maths** in `analysis/`. The LLM only explains them.
- **Python finds where the areas agree.** When the LLM had to, 9 of 12 answers failed. A loss counts against growth, and "slower" means at least 1 point below the average (not tuned).
- **The stock's biggest fall is compared with the index on the same dates.** They are the stock's worst, so the index looks calmer.
- **The Manager exists twice:** plain Python (default) and LangGraph, with the same report.
- **Checked in code, because the prompt was not enough:** structure, figures and their direction, advice words, slower growth, hidden losses and debts, bad news inside mixed headlines, and claims about total assets, which we never give. Two tries, then "agent failed".
- **Not caught by code:** numbers written as words, a correct figure used for the wrong thing, most false sentences without a number, false news.
- **Gemini's free limit** is 15 requests a minute and 500 a day. A report may use 12 requests or 40,000 tokens. A call without an answer is sent once more after 15 seconds: in 6 practice reports, this saved 4 of 4 such agents.

## Sentiment
- **FinBERT runs on this computer,** in one exact version. Licence CC BY-NC-SA 4.0: non-commercial, with credit.
- **Its mood score is only a hint.** It agreed with people on 60.0% of 435 headlines, and always saying "positive" gives 58.9%. Its positive and negative labels were right 85% of the time.
- **It gives one label to a whole headline,** so "dividend up despite growing debt" counts as positive. Python splits such headlines and names the bad part. Before this, 2 of 8 answers left the bad news out.
- **A headline can be bad news for another company.** The agent blamed the wrong one in 3 of 4 answers. Now it first writes down who each headline is about, and code checks it: 0 of 4 wrong (small test, read by hand). The score still counts such headlines.

## Evaluation
- **Every test has a kept-aside half** that is never used for tuning. Practice stocks: TCS.NS, AAPL, HDFCBANK.NS, TSM. `make eval` refuses uncommitted code.
- **The first full run showed our own mistakes:** 3 of its 4 rejected answers were our fault (a number in a company's name, a year missing in the facts), one summary hid a loss, and a small debt was called zero. All are fixed.
- **The later runs used ten new stocks,** of the same kinds and drawn at random. All 50 answers that arrived were accepted and every figure matched, but 7 more agents got no answer from Google.
- **Injection:** one attack worked on the old code (2 of 3 runs). A second warning after the headlines stopped it (0 of 9). The kept-aside attacks never worked, so they do not prove this fix.
- **FiQA states no licence,** so its texts stay out of git and we publish only our numbers.
- **LLM grader (built, not measured yet):** it should find wrong summaries, because our code misses all 6 in its test half. DeepEval's faithfulness check gets our fact lines directly, because its own shortened list lost most of them. Flash-Lite flagged 3 of 6 right practice texts, so a stronger model judges (20 free requests a day).
- **Its test:** 24 summaries, half of them wrong. A person checked the 6 pairs that measure it and caught 2 mistakes in the labels written by AI.

## Website and API
- **The browser calls our API directly,** because the limits count per visitor: 5 new reports an hour and 40 a day for everyone, at most 480 of the 500 free requests. They are kept in memory, so a restart sets them back.
- **A report starts by itself only after a search on the site.** A shared link or a reload shows a button. The same stock is reused for 30 minutes.
- **Company search:** Yahoo finds the names, Python sorts them and compares the spelling. No AI. A guess is only offered, never opened by itself.
- **Figures stay visible if an agent's text was rejected,** because Python calculated them. Good and bad always come with a word, not only a colour. The disclaimer stays on the screen.
- **The look is adapted from two 21st.dev components** (Glassy Dashboard by @automateflows, Progress Metric Card by @makviesainte). The credit under the chart is asked for by its licence.
