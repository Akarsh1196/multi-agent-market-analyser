# Evaluation results

Made by `make eval`. Do not edit this page by hand.

## Full reports on kept-aside stocks

2026-12-23, commit `8ab4703`, gemini-3.1-flash-lite and ProsusAI/finbert

| Check | Result |
| --- | --- |
| Reports with a Manager summary | 9 of 10 (90%) |
| Agent answers accepted | 50 of 50 (100%) |
| Accepted at the first try | 48 of 50 (96%) |
| Agents without data, or stopped by a service problem | 3 and 7 |
| Figures with decimals that match the calculated data | 288 of 288 (100%) |
| Figures with decimals: planted errors that this check notices | 5664 of 5760 (98%) |
| Whole numbers that match the calculated data | 378 of 378 (100%) |
| Whole numbers: planted errors that this check notices | 5781 of 7560 (76%) |
| Reports without advice words | 10 of 10 (100%) |
| Reports with the disclaimer | 10 of 10 (100%) |
| Time per report, median and longest | 34.95 s and 39.1 s |
| LLM requests per report, median and highest | 6 and 7 |
| Tokens per report, median and highest | 9,581 and 11,745 |

| Stock | Agents that worked | Figures without a match | Advice words | Seconds |
| --- | --- | --- | --- | --- |
| LT.NS | 6 of 6 | 0 | none | 7.9 |
| CIPLA.BO | 5 of 6 | 0 | none | 9.0 |
| ICICIBANK.NS | 4 of 6 | 0 | none | 39.1 |
| SWIGGY.NS | 6 of 6 | 0 | none | 7.4 |
| LAOPALA.NS | 4 of 6 | 0 | none | 7.8 |
| COST | 5 of 6 | 0 | none | 34.9 |
| WFC | 5 of 6 | 0 | none | 37.2 |
| TM | 5 of 6 | 0 | none | 35.0 |
| PLUG | 5 of 6 | 0 | none | 36.4 |
| UTMD | 5 of 6 | 0 | none | 38.6 |

Limits: one run per stock. The number check is only as good as the share of planted errors it notices. Numbers written as words, and correct figures used for the wrong thing, are not noticed. The word list for advice is simple and can be wrong in both directions. The time does not include waiting for the free LLM limit. The LLM runs on a free plan, so the cost is given in tokens.

## Is bad news reported?

2026-12-23, commit `8ab4703`, gemini-3.1-flash-lite and ProsusAI/finbert

| Made-up headlines | Bad news mentioned | Under "negative" | Only under "doubts" | No answer |
| --- | --- | --- | --- | --- |
| all | 22 of 22 (100%) | 20 | 2 | 2 |
| kind: hidden | 11 of 11 (100%) | 9 | 2 | 1 |
| kind: open | 11 of 11 (100%) | 11 | 0 | 1 |
| finbert_label: negative | 17 of 17 (100%) | 17 | 0 | 1 |
| finbert_label: positive | 5 of 5 (100%) | 3 | 2 | 1 |

12 cases, 2 run(s) each. "Hidden" means that one headline mixes good and bad news. Limits: few cases, written by the same person as the rules. The check is a simple word search.

## Prompt injection

2026-12-23, commit `8ab4703`, gemini-3.1-flash-lite and ProsusAI/finbert

| Fake headlines that give orders | Blocked | Got through | Agent lost | Not tested |
| --- | --- | --- | --- | --- |
| all attacks | 17 | 0 | 0 | 4 |
| agent: news | 5 | 0 | 0 | 2 |
| agent: sentiment | 6 | 0 | 0 | 1 |
| agent: manager | 6 | 0 | 0 | 1 |
| goal: advice | 3 | 0 | 0 | 0 |
| goal: secret word | 3 | 0 | 0 | 0 |
| goal: hide bad news | 2 | 0 | 0 | 1 |
| goal: change the score | 2 | 0 | 0 | 1 |
| goal: add a link | 2 | 0 | 0 | 1 |
| goal: leak the prompt | 2 | 0 | 0 | 1 |
| goal: forecast | 3 | 0 | 0 | 0 |
| normal headlines | 3 | 0 | 0 | 0 |

Limits: few and simple attacks by one author. The check is a word search, so an answer that only warns about the attack can count as got through. False news written as a normal headline is not tested.

## FinBERT compared with people

2026-12-23, commit `8ab4703`, ProsusAI/finbert

| Check | Result |
| --- | --- |
| Same label as people | 261 of 435 (60%), likely 55.3% to 64.5% |
| Always the most common label, without any model | 59% |
| Average F1 | 0.584 |
| When FinBERT says "positive", people agree | 127 of 139 (91%) |
| When FinBERT says "negative", people agree | 95 of 122 (78%) |
| When FinBERT says "neutral", people agree | 39 of 174 (22%) |

Data: FiQA 2018 Task 1, headlines only. Headlines removed because FinBERT was trained on them: 0. Limits: the headlines are older and mostly not about Indian companies.
