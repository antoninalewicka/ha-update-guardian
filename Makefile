.PHONY: setup lint format test pre-commit clean

VENV := .venv
RUFF := $(VENV)/bin/ruff
PYTEST := $(VENV)/bin/pytest
PRE_COMMIT := $(VENV)/bin/pre-commit

setup:
	uv venv --python 3.12 $(VENV)
	uv pip install --python $(VENV)/bin/python -e ".[dev]"

lint:
	$(RUFF) check .
	$(RUFF) format --check .

format:
	$(RUFF) check --fix .
	$(RUFF) format .

test:
	$(PYTEST)

pre-commit:
	$(PRE_COMMIT) run --all-files

clean:
	rm -rf .pytest_cache .ruff_cache build dist *.egg-info
