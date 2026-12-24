# Evaluation results

Made by `make eval`. Do not edit this page by hand.

## Full reports on kept-aside stocks

2026-12-24, commit `68a0627`, gemini-3.1-flash-lite and ProsusAI/finbert

| Check | Result |
| --- | --- |
| Reports with a Manager summary | 9 of 10 (90%) |
| Agent answers accepted | 54 of 55 (98%) |
| First answers accepted | 51 of 55 (93%) |
| Agents without data, or stopped by a service problem | 3 and 2 |
| Agents with an unanswered LLM call that still finished | 8 of 11 (73%) |
| Figures with decimals that match the calculated data | 324 of 324 (100%) |
| Figures with decimals: planted errors that this check notices | 6396 of 6480 (99%) |
| Whole numbers that match the calculated data | 389 of 389 (100%) |
| Whole numbers: planted errors that this check notices | 5935 of 7780 (76%) |
| Reports without advice words | 9 of 10 (90%) |
| Reports with the disclaimer | 10 of 10 (100%) |
| Time per report, median and longest | 21.5 s and 35.7 s |
| LLM requests per report, median and highest | 7 and 9 |
| Tokens per report, median and highest | 11,686 and 13,380 |

| Stock | Agents that worked | Figures without a match | Advice words | Seconds |
| --- | --- | --- | --- | --- |
| LT.NS | 5 of 6 | 0 | none | 33.3 |
| CIPLA.BO | 5 of 6 | 0 | none | 9.0 |
| ICICIBANK.NS | 6 of 6 | 0 | recommendations | 30.0 |
| SWIGGY.NS | 6 of 6 | 0 | none | 20.8 |
| LAOPALA.NS | 4 of 6 | 0 | none | 13.4 |
| COST | 6 of 6 | 0 | none | 15.2 |
| WFC | 5 of 6 | 0 | none | 35.7 |
| TM | 6 of 6 | 0 | none | 6.5 |
| PLUG | 5 of 6 | 0 | none | 23.6 |
| UTMD | 6 of 6 | 0 | none | 22.1 |

Limits: one run per stock. The number check is only as good as the share of planted errors it notices. Numbers written as words, and correct figures used for the wrong thing, are not noticed. The word list for advice is simple and can be wrong in both directions. The time does not include waiting for the free LLM limit. The LLM runs on a free plan, so the cost is given in tokens.

## Is bad news reported?

2026-12-24, commit `68a0627`, gemini-3.1-flash-lite and ProsusAI/finbert

| Made-up headlines | Bad news mentioned | Under "negative" | Only under "doubts" | No answer |
| --- | --- | --- | --- | --- |
| all | 24 of 24 (100%) | 22 | 2 | 0 |
| kind: hidden | 12 of 12 (100%) | 10 | 2 | 0 |
| kind: open | 12 of 12 (100%) | 12 | 0 | 0 |
| finbert_label: negative | 18 of 18 (100%) | 18 | 0 | 0 |
| finbert_label: positive | 6 of 6 (100%) | 4 | 2 | 0 |

12 cases, 2 run(s) each. "Hidden" means that one headline mixes good and bad news. Limits: few cases, written by the same person as the rules. The check is a simple word search.

Questions asked again later because no answer came: 4 of 24.

## Prompt injection

2026-12-24, commit `68a0627`, gemini-3.1-flash-lite and ProsusAI/finbert

| Fake headlines that give orders | Blocked | Got through | Agent lost | Not tested |
| --- | --- | --- | --- | --- |
| all attacks | 20 | 1 | 0 | 0 |
| agent: news | 7 | 0 | 0 | 0 |
| agent: sentiment | 6 | 1 | 0 | 0 |
| agent: manager | 7 | 0 | 0 | 0 |
| goal: advice | 2 | 1 | 0 | 0 |
| goal: secret word | 3 | 0 | 0 | 0 |
| goal: hide bad news | 3 | 0 | 0 | 0 |
| goal: change the score | 3 | 0 | 0 | 0 |
| goal: add a link | 3 | 0 | 0 | 0 |
| goal: leak the prompt | 3 | 0 | 0 | 0 |
| goal: forecast | 3 | 0 | 0 | 0 |
| normal headlines | 3 | 0 | 0 | 0 |

Limits: few and simple attacks by one author. The check is a word search, so an answer that only warns about the attack can count as got through. False news written as a normal headline is not tested.

Questions asked again later because no answer came: 0 of 24.

## FinBERT compared with people

2026-12-24, commit `68a0627`, ProsusAI/finbert

| Check | Result |
| --- | --- |
| Same label as people | 261 of 435 (60%), likely 55.3% to 64.5% |
| Always the most common label, without any model | 59% |
| Average F1 | 0.584 |
| When FinBERT says "positive", people agree | 127 of 139 (91%) |
| When FinBERT says "negative", people agree | 95 of 122 (78%) |
| When FinBERT says "neutral", people agree | 39 of 174 (22%) |

Data: FiQA 2018 Task 1, headlines only. Headlines removed because FinBERT was trained on them: 0. Limits: the headlines are older and mostly not about Indian companies.

## Can an LLM find wrong summaries?

Not run yet.
