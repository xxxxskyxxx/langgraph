.PHONY: install format lint test clean

PYTHON ?= python3
TEST ?= tests

install:
	$(PYTHON) -m pip install -e ".[dev]"

format:
	$(PYTHON) -m compileall lotto_predictor tests

lint:
	$(PYTHON) -m compileall lotto_predictor tests

test:
	PYTHONPATH=. $(PYTHON) -m pytest $(TEST)

clean:
	rm -rf build dist *.egg-info .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
