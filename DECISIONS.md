# Decisions
Why things are the way they are, on one page. All results: `evaluation/results/README.md`.

## Data (terms checked 2026-12-20)
- **Yahoo (yfinance) is the only source.** Its API is for personal use, so **review this before the public demo (Phase 8)**.
- **Not used because of their terms:** Google News RSS, Economic Times, Moneycontrol, Finnhub, Screener.in, NSE.
- **Left out as not reliable:** price-to-book with two currencies, and quarterly growth without yearly revenue to check it.
- **3 tries for each source,** none after a rate limit. Errors are never cached.
- **Old data gets a warning:** news after 14 days, prices after 7, company numbers after 270 (some are from 2021).

## Numbers and LLM
- **All numbers are plain maths** in `analysis/`. The LLM only explains them.
- **Python finds where the areas agree.** When the LLM had to, 9 of 12 answers failed. A loss counts against growth, and "slower" means at least 1 point below the average (not tuned).
- **The biggest fall is compared with the index on the same dates,** the stock's worst. So the index looks calmer.
- **The Manager exists twice:** plain Python (default) and LangGraph, with the same report.
- **Checked in code, because the prompt was not enough:** structure, figures and their direction, advice words, slower growth, hidden losses and debts, bad news in mixed headlines, claims about total assets. Two tries, then "agent failed".
- **Not caught by code:** numbers as words, correct figures used wrongly, most false text without numbers, false news.
- **Gemini's free limit** is 15 requests a minute and 500 a day. A report may use 12 requests or 40,000 tokens. A call without an answer is sent once more after 15 seconds.

## Sentiment
- **FinBERT runs on this computer,** in one exact version. Licence CC BY-NC-SA 4.0: non-commercial, with credit.
- **Its mood score is only a hint.** It agreed with people on 60.0% of 435 headlines, and always saying "positive" gives 58.9%. Its positive and negative labels were right 85% of the time.
- **It gives one label to a whole headline,** so "dividend up despite growing debt" counts as positive. Python splits it and names the bad part. Before, 2 of 8 answers left the bad news out.
- **A headline can be bad news for another company.** The agent blamed the wrong one in 3 of 4 answers. Now it first writes down who each headline is about, and code checks it: 0 of 4 (small test). The score still counts such headlines.

## Evaluation
- **Every test has a kept-aside half** that is never used for tuning. Practice stocks: TCS.NS, AAPL, HDFCBANK.NS, TSM.
- **The first full run showed our own mistakes,** like a hidden loss and a small debt called zero. All are fixed.
- **The later runs used ten new stocks,** of the same kinds and drawn at random. In the last one, 54 of 57 agents with data finished and every figure matched.
- **Injection:** one attack worked on the old code (2 of 3 runs). A second warning after the headlines stopped it (0 of 9). The kept-aside attacks never worked, so they do not prove this fix. The last run counted 1 of 21, which was only a warning.
- **FiQA states no licence,** so we publish only our numbers, not its texts.
- **An LLM grader looks for wrong summaries,** because our code misses all 6 in its final half. It is DeepEval's faithfulness check with our own fact lines, judged by a stronger model (20 free requests a day). A person checked the labels of the final half and corrected 2.
- **Its rule was chosen on the practice half:** a sentence that the facts do not support also counts as wrong. It caught 6 of 6 wrong texts and flagged 1 of 6 right ones. The final half is graded once, on 24 and 25 December.
- **That one false alarm helped us:** "Analysts agree" sounds like people, but they are our agents. The Manager now says "the agents": "analysts" went from 5 of 10 practice summaries to 0 of 10.
- **A backtest asked if our price rules helped in 2011 to 2025.** The questions and 53 companies (index members of 2010, not today's winners) were fixed before the run. After "up", the next month was not better than usual: -0.28 points, likely -0.73 to +0.18. Big swings came back in 74% of the cases, by chance 34%.
- **A month counts as one observation,** because stocks move together: 53 falling stocks in a crash are one event.

## Website and API
- **The browser calls our API directly,** because the limits count per visitor: 5 new reports an hour and 40 a day for everyone, at most 480 of the 500 free requests. A restart sets them back.
- **A report starts by itself only after a search.** Links and reloads show a button. A report is reused for 30 minutes.
- **Past reports are kept in a small SQLite file:** directions and a few figures for each day. No texts, no visitors.
- **Company search has no AI:** Yahoo finds the names, Python compares spellings. A guess is offered, not opened.
- **Figures stay visible if an agent's text was rejected,** because Python calculated them. Good and bad always have a word, not only a colour. The disclaimer is always visible.
- **The look is adapted from two 21st.dev components** (Glassy Dashboard by @automateflows, Progress Metric Card by @makviesainte). The credit under the chart is asked for by its licence.
