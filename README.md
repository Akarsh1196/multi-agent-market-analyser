# Market Analyst: a team of AI agents studies one stock

**Live demo:** https://multi-agent-market-analyser.vercel.app<br>
**API:** https://market-analyst-demo.onrender.com/api/health<br>
**Video of a real run:** plays below, or [download it in better quality](https://github.com/Akarsh1196/multi-agent-market-analyser/raw/main/docs/real-run.mp4) (62 seconds, no sound)

You type a stock. Five agents (News, Fundamentals, Technical, Sentiment, Risk) study it at the same time, and a Manager writes one report that shows where they agree and disagree. You can watch each agent finish.

**For research and learning only. Not financial advice.** The app is told never to say buy, sell or hold, and code checks the answers for it.

![Recording of a real run: a search, six agents at work, and the debate](docs/real-run.gif)

## Demo and video

- **The live demo shows three made-up companies,** because Yahoo's data may not be redistributed. The real agents wrote those reports once, and the demo plays them back. No LLM runs there.
- **The video shows the same app on my computer** with a real company and live agents, recorded on 27 December 2026 at real speed. Yahoo's figures, the charts, the headlines and the texts that repeat them are blurred.
- **It is the fourth take.** All six agents finished each time, but in the first three takes our checks rejected one side of the Bull vs Bear debate. Most of these rejections were false alarms, and I have fixed the checks since (see below).
- **The free server sleeps without visitors,** so the first page can take about a minute.

## How it works

```mermaid
flowchart TD
    U[Website: Next.js] -->|ticker| A[API: FastAPI]
    A --> D[Data tools: prices, company numbers, headlines<br/>Yahoo Finance, cached]
    D --> P[Python calculates every figure]
    D --> F[FinBERT scores the headlines]
    P --> T[Technical agent]
    P --> FU[Fundamentals agent]
    P --> R[Risk agent]
    D --> N[News agent]
    F --> S[Sentiment agent]
    T & FU & R & N & S --> C[Checks in code:<br/>structure, figures, advice words]
    C --> M[Manager agent, same checks]
    M --> O[Report with sources and data times]
    O -->|live messages, SSE| U
    O -.->|on request| B[Bull vs Bear debate]
```

An answer that breaks a check is sent back once. If the second one fails too, the report says "agent failed" and still shows the rest.

### What is AI and what is not

| Part | What it is |
| --- | --- |
| P/E, growth, RSI, moving averages, volatility, beta, biggest fall | Plain maths in Python |
| Where the areas agree or disagree | Simple rules in Python |
| Mood of each headline | FinBERT, a ready-made model that runs locally. I did not train it |
| Texts of the agents, the Manager and the debate | An LLM (Gemini 3.1 Flash-Lite) |
| Company search | No AI: Yahoo finds the names, Python compares spellings |

### Also built

- **Bull vs Bear debate:** two agents argue about a finished report, and the Manager weighs their evidence.
- **History:** SQLite keeps the directions of past reports and shows what changed.
- **Compare:** two stocks side by side, without a winner.
- **Two versions of the flow:** plain Python (default) and LangGraph. In both, CrewAI runs each agent.

## Results

All numbers come from saved test runs, with dates and commits in the [full results](evaluation/results/README.md). **The samples are small.** The ten test stocks were kept aside while building.

| Question | Result |
| --- | --- |
| Do the figures with decimals in the reports match the data? | 324 of 324, in 10 reports. The check noticed 99% of planted errors |
| Do the whole numbers match? | 389 of 389, but this check noticed only 76% of planted errors |
| Are the agents' answers accepted by our checks? | 54 of 55 after at most two tries |
| Did the Manager write a summary? | 9 of 10 reports |
| Reports without advice words | 9 of 10. The tenth used the word "recommendations" |
| Orders hidden in headlines that were blocked | 20 of 21 for the report agents, 14 of 15 in the debate |
| Bad news in made-up headlines that was mentioned | 24 of 24 answers, about 12 cases |
| Does FinBERT agree with people? | 60% of 435 headlines. Always saying "positive" gives 59% |
| Time per report | 21.5 seconds (median), 35.7 at most, without waiting for the free LLM limit |
| LLM use per report | 7 requests and 11,686 tokens (median), on a free plan |

### What did not work

- **My own checks rejected right answers in the debate.** I repeated 23 debates on 6 stocks: the checks had stopped 8 of them, mostly for true figures whose source was not named. After the fix it was 1 of 23, and 0 of 12 on 6 other stocks. The checks still noticed 1,323 of 1,344 planted wrong figures.
- **The free LLM is sometimes too slow.** In the last test of 10 debates, 2 did not finish for this reason.
- **The price rules did not predict anything I can prove.** In a look back at 53 companies from 2011 to 2025, the month after an "up" trend was 0.28 points worse than usual, and the likely range (-0.73 to +0.18) includes zero. Stocks with big swings did often have big swings again: 74%, by chance 34%.
- **An LLM as a grader for wrong summaries missed its bar.** It caught 4 of 6, and I had set at least 5 before the test. The app does not use it.
- **FinBERT's mood score is only a hint,** as the table shows.

### Known limits

- Code does not notice numbers written as words, correct figures used in a wrong way, or false news that reads like normal news.
- The attacks and test cases are few and simple, and I wrote them myself.
- Yahoo is the only source, and many fields are missing for some stocks. The report then says "not enough data".

## Safety

- **Prompt injection:** outside text is cleaned, shortened and put between random markers, and the agents are told that it is data. This lowers the risk but does not remove it.
- **Limits:** 12 LLM requests or 40,000 tokens per report, 5 new reports and 5 debates an hour per visitor, and 480 LLM requests a day for everyone.
- **API:** only the website's address may use it from a browser, tickers are checked, and no keys are in the website.

## Run it yourself

You need Python 3.12 and Node.js. I tested these steps on a Mac only.

**1. The demo: no key, no LLM, made-up companies**

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-demo.txt
API_MODE=demo make api
```

In a second terminal:

```bash
make web-setup
NEXT_PUBLIC_DEMO=1 make web
```

Open http://localhost:3000.

**2. Real stocks with live agents**

This needs a free [Gemini key](https://aistudio.google.com/apikey). FinBERT is about 440 MB.

```bash
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m scripts.download_finbert
cp .env.example .env
```

Put the key into `.env`, then start `API_MODE=live make api` and `make web`. Yahoo's data is for personal use, so do not put this version online.

**3. Tests and evaluation**

| Command | What it does |
| --- | --- |
| `make test` | 716 Python tests, no LLM |
| `make web-check` | Types, lint and 60 website tests |
| `make eval` | All evaluations except the LLM grader, then the results page. About 30 minutes and 200 of the 500 free LLM requests a day. First run `make eval-data` and `make backtest-data` |
| `make backtest` | The look back at the price rules, no LLM. Also needs `make backtest-data` |

## Folders

| Folder | Content |
| --- | --- |
| `tools/` | One function per data source, with cache and error handling |
| `analysis/` | All the maths and the FinBERT scores |
| `agents/` | The agents, their checks, both flows and the debate |
| `api/` | FastAPI, live messages and limits |
| `frontend/` | The website: Next.js, TypeScript, Tailwind, Lightweight Charts |
| `evaluation/` | Test cases, evaluations and results |
| `demo/` | The made-up companies |

Why things are the way they are: [DECISIONS.md](DECISIONS.md).

## Credits

- **[FinBERT](https://huggingface.co/ProsusAI/finbert)** by Prosus AI, licence CC BY-NC-SA 4.0 (non-commercial).
- **Prices, company numbers and headlines:** Yahoo Finance through yfinance, for personal use.
- **Test data:** FiQA 2018 (Maia et al.) and Financial PhraseBank (Malo et al.). Their texts are not in this repository.
- **Look:** adapted from two [21st.dev](https://21st.dev) components, Glassy Dashboard by @automateflows and Progress Metric Card by @makviesainte. Charts by TradingView Lightweight Charts.
