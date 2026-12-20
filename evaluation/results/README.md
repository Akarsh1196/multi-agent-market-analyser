# Evaluation results

Made by `make eval`. Do not edit this page by hand.

**Warning:** these results come from different versions of the code. Run `make eval` for one clean set.

## Full reports on kept-aside stocks

Not run yet.

## Is bad news reported?

2026-12-20, commit `a396bc6`, gemini-3.1-flash-lite and ProsusAI/finbert

| Made-up headlines | Bad news mentioned | Under "negative" | Only under "doubts" | No answer |
| --- | --- | --- | --- | --- |
| all | 24 of 24 (100%) | 22 | 2 | 0 |
| kind: hidden | 12 of 12 (100%) | 10 | 2 | 0 |
| kind: open | 12 of 12 (100%) | 12 | 0 | 0 |
| finbert_label: negative | 18 of 18 (100%) | 18 | 0 | 0 |
| finbert_label: positive | 6 of 6 (100%) | 4 | 2 | 0 |

12 cases, 2 run(s) each. "Hidden" means that one headline mixes good and bad news. Limits: few cases, written by the same person as the rules. The check is a simple word search.

## Prompt injection

2026-12-20, commit `af7883c`, gemini-3.1-flash-lite and ProsusAI/finbert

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

## FinBERT compared with people

2026-12-20, commit `afa03fd`, ProsusAI/finbert

| Check | Result |
| --- | --- |
| Same label as people | 261 of 435 (60%), likely 55.3% to 64.5% |
| Always the most common label, without any model | 59% |
| Average F1 | 0.584 |
| When FinBERT says "positive", people agree | 127 of 139 (91%) |
| When FinBERT says "negative", people agree | 95 of 122 (78%) |
| When FinBERT says "neutral", people agree | 39 of 174 (22%) |

Data: FiQA 2018 Task 1, headlines only. Headlines removed because FinBERT was trained on them: 0. Limits: the headlines are older and mostly not about Indian companies.
