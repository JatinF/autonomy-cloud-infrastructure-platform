PYTHON ?= python

.PHONY: install test test-unit test-chaos demo serve docker-up docker-down

install:
	pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest tests/ -v

test-unit:
	$(PYTHON) -m pytest tests/unit -v

test-chaos:
	$(PYTHON) -m pytest tests/chaos -v

demo:
	$(PYTHON) -m scripts.run_demo

serve:
	PYTHONPATH=.:src uvicorn main:app --app-dir services/fleet-api/src --host 0.0.0.0 --port 8000

docker-up:
	docker compose up -d

docker-down:
	docker compose down -v
