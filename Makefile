# On Windows without make, run the python -m commands directly (they're the same).
.PHONY: setup download convert newcomers curve composition test check lint

setup:
	pip install -e ".[dev]"

download:
	python -m retention.download

convert:
	python -m retention.convert

newcomers:
	python -m retention.newcomers

curve:
	python -m retention.curve

composition:
	python -m retention.composition all

check:
	python -m retention.checks

test:
	pytest -q

lint:
	ruff check . && ruff format --check .
