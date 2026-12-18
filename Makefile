PYTHON ?= python

.PHONY: install test test-unit test-chaos test-perf demo replay serve docker-up docker-down

install:
	pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest tests/ -v

test-unit:
	$(PYTHON) -m pytest tests/unit tests/contracts -v

test-chaos:
	$(PYTHON) -m pytest tests/chaos -v

test-perf:
	$(PYTHON) -m pytest tests/performance -v

demo:
	$(PYTHON) -m scripts.run_demo

replay:
	$(PYTHON) -m services.replay_engine.src.cli run --deployment airport-simulation-01 --scenario connectivity-loss --speed 10 --seed 42 --output reports/replay-results.json

serve:
	uvicorn services.fleet_api.src.main:app --host 0.0.0.0 --port 8000

docker-up:
	docker compose up -d

docker-down:
	docker compose down -v
