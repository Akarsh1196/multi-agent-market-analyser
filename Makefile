# One command for each common job.
PYTHON = .venv/bin/python
EVAL_PYTHON = .venv-eval/bin/python

.PHONY: test api web web-setup web-check eval eval-page eval-data eval-env debate backtest-data backtest grader-cases grader-dev grader-test demo-data

test:
	$(PYTHON) -m pytest -q

# Starts the web API on this computer: http://127.0.0.1:8000/docs
# --no-proxy-headers: otherwise a made-up X-Forwarded-For address gets around the limits per user.
# It plays back saved reports. For real ones, which use the LLM: API_MODE=live make api
# For the public demo with its made-up companies: API_MODE=demo make api
api:
	$(PYTHON) -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 3 --no-proxy-headers

# Starts the website on this computer: http://localhost:3000. It needs "make api" in a second terminal.
web:
	cd frontend && npm run dev

web-setup:
	cd frontend && npm ci

# Types, lint and tests of the website.
web-check:
	cd frontend && npm run check

# Runs every evaluation with the real LLM and writes evaluation/results/README.md
eval:
	$(PYTHON) -m evaluation.run_all

# Only rewrites the page from the saved results. Free.
eval-page:
	$(PYTHON) -m evaluation.page

# Only the Bull vs Bear debates about the saved reports, about 80 requests.
debate:
	$(PYTHON) -m evaluation.debate
	$(PYTHON) -m evaluation.page

# Downloads FinBERT and the two datasets for its test.
eval-data:
	$(PYTHON) -m scripts.download_finbert
	$(PYTHON) -m scripts.download_eval_data

# Would our price rules have helped in the last 15 years? No LLM. The prices are downloaded once and stay on this computer.
backtest-data:
	$(PYTHON) -m evaluation.backtest --data

backtest:
	$(PYTHON) -m evaluation.backtest
	$(PYTHON) -m evaluation.page

# The LLM grader has its own environment, because DeepEval needs older versions of some packages.
eval-env:
	python3.12 -m venv .venv-eval
	$(EVAL_PYTHON) -m pip install -r requirements-eval.txt

# Builds the 24 cases from the saved reports. No LLM.
grader-cases:
	$(PYTHON) -m evaluation.grader_cases

# Grades the dev half with the judge LLM, about 25 to 30 requests. The free limit is 20 a day, so continue the
# next day with: make grader-dev ARGS=--resume
grader-dev:
	$(EVAL_PYTHON) -m evaluation.grader --half dev $(ARGS)

# Measures the grader on the other half. Only once, after its rule was chosen and committed. It also takes two days.
grader-test:
	$(EVAL_PYTHON) -m evaluation.grader --half test $(ARGS)

# Makes the made-up companies of the public demo. The real agents write the reports, about 30 LLM requests.
demo-data:
	$(PYTHON) -m demo.build $(ARGS)
