PY ?= python3

.PHONY: build packs release schema test clean

build:
	$(PY) tools/build.py

packs:
	$(PY) tools/packs.py

schema:
	$(PY) tools/schema.py

release:
	@test -n "$(VERSION)" || { echo 'make release VERSION=X.Y.Z' >&2; exit 1; }
	$(PY) tools/release.py $(VERSION)

test: build
	$(PY) -m pytest -q tests

clean:
	rm -rf dist .pytest_cache
