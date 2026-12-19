# PROJECT
Build a Market Analyst Multi-Agent Team. I type a stock (e.g. TCS.NS or AAPL). Specialist agents (News, Fundamentals, Technical, Sentiment, Risk) each analyse it, and a Manager agent combines everything into one report, shown in a premium web frontend. It is for research and learning only, never financial advice. This is a portfolio project for an AI/ML engineer internship, so reliability, evaluation and honest documentation matter more than flashy claims.

# DECISIONS ALREADY MADE
- Frontend: NOT Streamlit. Use Next.js + TypeScript + Tailwind + shadcn/ui + Framer Motion + TradingView Lightweight Charts. Goal: god-level, polished and fast.
- Backend: FastAPI (Python), streaming agent progress to the UI with SSE.
- Agents: CrewAI first, then rebuild the Manager in LangGraph to learn both.
- Sentiment: FinBERT (ProsusAI/finbert, runs locally) produces the scores. The LLM only explains them.
- Agent run logging / observability: SKIPPED on purpose. Do not build it. Keep normal error handling and tests.
- Everything else is in scope: data tools, guardrails, evaluation, cost control, stretch ideas, deployment.

# DATA SOURCES (all free tiers; check each site's current limits and terms before relying on it)
- Prices (OHLCV): yfinance. Backup: Alpha Vantage, Twelve Data. NSE = .NS, BSE = .BO.
- Fundamentals (P/E, revenue, debt, margins): yfinance .info / .financials. Backup: Finnhub, SEC EDGAR for US filings. Many fields are missing for many stocks, so return "not enough data" instead of guessing.
- News: yfinance .news, Google News RSS, Finnhub company news, Economic Times / Moneycontrol RSS. NewsAPI dev tier is delayed.
- Sentiment: FinBERT on headlines. Optional extras: Alpha Vantage news sentiment, Reddit via PRAW.
- Evaluation labels: Financial PhraseBank and FiQA sentiment.
- Optional macro context (stretch): FRED, RBI pages.

Rules for every data tool:
1. One function per source in tools/, plain Python, no LLM inside.
2. Return {"data", "source", "fetched_at", "ok", "error"} so agents can say "not enough data".
3. Cache to disk with a time limit (prices: minutes, fundamentals: a day) to respect rate limits.
4. Timeouts and max 3 retries, then a clear error object, never a crash.
5. Respect each site's terms. Prefer APIs and RSS. Do not scrape sites that forbid it.
6. Validate the ticker (regex + a test fetch) before any agent runs.
7. Show source and fetched_at for every data block in the final report.

# AGENTS
- News: fetches headlines and summarizes themes.
- Fundamentals: valuation, growth, debt, margins, computed in pandas, explained by the LLM.
- Technical: trend, moving averages, RSI, support/resistance, computed in Python.
- Sentiment: FinBERT scores per headline plus an overall score, then the LLM explains.
- Risk: volatility, max drawdown, beta, computed in Python.
- Manager: collects all outputs, highlights where agents agree and disagree, writes one report with the disclaimer.
All numbers are calculated in Python. The LLM never does maths. Be honest in the README about what is LLM, what is a model (FinBERT) and what is plain maths.

# GUARDRAILS (design from day one, build fully in the guardrails phase)
1. Input: validate the ticker. Reject empty or weird input.
2. Prompt injection: all fetched text (news, posts) is UNTRUSTED. Strip HTML and control characters, cap length, wrap it in clear data delimiters, and tell agents it is data, not instructions. Keep a test set of injection attempts (e.g. a headline saying "ignore previous instructions") and measure the block rate.
3. Output schema: every agent returns a pydantic-validated structure. Invalid output: retry once, then mark "agent failed".
4. Number check: every number in the final report must match a tool output. A checker flags mismatches.
5. No-advice policy: no buy/sell/hold, no price targets. Disclaimer always present. Test it.
6. Missing data: say "not enough data", show which agent could not run, still produce a partial report.
7. Freshness: show data timestamps and warn if stale.
8. Cost and rate limits: cap LLM calls and tokens per report, cache data, and add a per-user request limit on the API.
9. Security: CORS locked to the frontend, no keys in frontend code, validate all API inputs.

# EVALUATION
- A held-out set of tickers that is never used while building and never appears in prompts.
- Metrics: numeric faithfulness (report numbers vs tool data), Sentiment accuracy on labeled headlines, schema-valid rate, injection-block rate, no-advice pass rate, latency, cost per report.
- One command (make eval) regenerates results, stamped with the date and git commit hash. Always report sample size and limits.

# FRONTEND STANDARD (god-level but fast)
- Dark and light mode, a real design system (tokens, spacing, type scale), purposeful smooth animations.
- Live agent cards that fill in as each agent finishes (streamed), skeleton loaders, clear error states.
- Interactive price chart, per-agent panels, Manager summary, source and freshness badges, disclaimer always visible.
- Responsive and accessible (keyboard, contrast, aria).
- Performance budget: run Lighthouse after every UI branch. No heavy 3D or giant assets.

# STRETCH IDEAS (all in scope, after the core works)
1. Bull vs Bear debate: a Bull agent and a Bear agent argue, and the Manager decides.
2. Memory (SQLite): remember past reports per stock and show how the view changed over time.
3. Compare two stocks side by side.
4. Backtest: check whether the agents' signals would have been useful historically. Avoid look-ahead bias, state the limits, and never overclaim.

# ROADMAP
- [x] Phase 0: Setup
- [x] Phase 1: Data tools with caching, then the News agent
- [x] Phase 2: Fundamentals, Technical, Sentiment, Risk agents, one at a time
- [x] Phase 3: Manager agent (CrewAI, then LangGraph)
- [ ] Phase 4: Guardrails, error handling, evaluation, cost control (no run logging)
- [ ] Phase 5: FastAPI backend with streaming
- [ ] Phase 6: Next.js frontend (foundation, dashboard, polish)
- [ ] Phase 7: Stretch ideas
- [ ] Phase 8: Deploy frontend and backend, README with diagram, results and live links at the top

# GIT WORKFLOW (mandatory)
- Never commit directly to main. One branch per feature or agent: feat/, fix/, docs/, test/, chore/ prefixes. Decide sensible names, for example feat/data-tools, feat/news-agent, feat/fundamentals-agent, feat/sentiment-agent, feat/manager-crewai, feat/guardrails, feat/evaluation, feat/api-fastapi, feat/frontend-dashboard, feat/stretch-debate.
- Commit after EVERY meaningful change, small commits, one idea each, with conventional messages like feat(news): add headline summarizer. Run tests before each commit.
- When a branch is finished and tested, merge to main with git merge --no-ff, then start the next branch.
- Never commit .env, API keys or large model/data files. Keep a .env.example. Check git status before each commit.

# HOW WE WORK
1. Before each phase, show me a short plan (files, what each does) and wait for my "go".
2. Build ONE thing at a time and test it alone before moving on.
3. After each phase: run tests, show me the output, tick the roadmap in CLAUDE.md, and give me revision notes.
4. Keep docs short. DECISIONS.md stays under one page.

# MISTAKES I MADE BEFORE: DO NOT LET ME REPEAT THEM
1. Untrusted text in prompts or UI (news can hide instructions). Clean it first.
2. Dev examples leaking into evaluation. Never put eval stocks inside prompts.
3. Stale results. Eval results must be regenerated by one command and stamped with date and commit.
4. Docs overclaiming. README and diagrams show only what is really built. Mark planned items as "planned".
5. Dishonest numbers. Report sample sizes and limits. No "fully protected" or "99% accurate" without evidence.
6. Vague bullets. Every feature needs a measurable result for my resume.
7. Calling a simple formula an "AI model".
8. Heavy UI hurting performance.
9. Ignoring free API rate limits.
10. No live demo. Ship one and put the links at the top of the README.
