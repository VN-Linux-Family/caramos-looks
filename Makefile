PY ?= python3

.PHONY: build packs test clean

build:
	$(PY) tools/build.py

packs:
	$(PY) tools/packs.py

test: build
	$(PY) -m pytest -q tests

clean:
	rm -rf dist .pytest_cache
