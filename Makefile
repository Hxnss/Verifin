.PHONY: setup setup-all seed pipeline-run quality-check ingest-sec lint test eval ui mcp serve docker-up docker-down

PYTHON := .venv/bin/python
PYTEST := .venv/bin/pytest
RUFF := .venv/bin/ruff
VERIFIN := .venv/bin/verifin

setup:
	uv venv
	uv pip install --python $(PYTHON) -e ".[dev]"

setup-all:
	uv venv
	uv pip install --python $(PYTHON) -e ".[dev,parsing,prod-ai,data-eng]"

seed:
	$(VERIFIN) seed

pipeline-run:
	$(VERIFIN) pipeline-run

quality-check:
	$(VERIFIN) quality-check

ingest-sec:
	$(VERIFIN) ingest-sec AAPL NVDA MSFT JPM TSLA

lint:
	$(RUFF) check src tests evals ui

test:
	$(PYTEST) -v

eval:
	$(PYTHON) evals/run_eval.py --benchmark-cache

ui:
	.venv/bin/streamlit run ui/app.py

mcp:
	$(VERIFIN) mcp

serve:
	$(VERIFIN) serve

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
