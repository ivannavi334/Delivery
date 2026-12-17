.PHONY: check lint format format-check type-check security complexity hooks test test-all

check: lint format-check type-check security complexity

lint:
	poetry run ruff check src tests

format:
	poetry run ruff check --fix src tests
	poetry run black src tests

format-check:
	poetry run black --check src tests

type-check:
	poetry run mypy src

security:
	poetry run bandit -r src

complexity:
	poetry run radon cc --show-complexity --average src

hooks:
	poetry run pre-commit install

test:
	poetry run pytest --cov=src --cov-report=term-missing

test-all:
	poetry run pytest -o addopts= --cov=src --cov-report=term-missing
