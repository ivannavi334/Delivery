.PHONY: check lint format format-check type-check security complexity hooks

check: lint format-check type-check security complexity

lint:
	poetry run ruff check src

format:
	poetry run ruff check --fix src
	poetry run black src

format-check:
	poetry run black --check src

type-check:
	poetry run mypy src

security:
	poetry run bandit -r src

complexity:
	poetry run radon cc --show-complexity --average src

hooks:
	poetry run pre-commit install
