# One command for each common job.
PYTHON = .venv/bin/python

.PHONY: test eval eval-page eval-data

test:
	$(PYTHON) -m pytest -q

# Runs every evaluation with the real LLM and writes evaluation/results/README.md
eval:
	$(PYTHON) -m evaluation.run_all

# Only rewrites the page from the saved results. Free.
eval-page:
	$(PYTHON) -m evaluation.page

# Downloads FinBERT and the two datasets for its test.
eval-data:
	$(PYTHON) -m scripts.download_finbert
	$(PYTHON) -m scripts.download_eval_data
