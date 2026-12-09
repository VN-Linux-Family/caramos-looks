PY ?= python3

.PHONY: build test clean

build:
	$(PY) tools/build.py

test: build
	$(PY) -m pytest -q tests

clean:
	rm -rf dist .pytest_cache
