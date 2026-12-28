.PHONY: setup setup-all seed ingest-sec lint test eval serve docker-up docker-down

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

ingest-sec:
	$(VERIFIN) ingest-sec AAPL NVDA MSFT

lint:
	$(RUFF) check src tests evals

test:
	$(PYTEST) -v

eval:
	$(PYTHON) evals/run_eval.py

serve:
	$(VERIFIN) serve

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
