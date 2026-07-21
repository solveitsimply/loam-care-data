# Loam care data — build and integrity checks. Python 3 stdlib only, no deps.

PYTHON ?= python3

.PHONY: all build check clean

all: build check

build:
	$(PYTHON) build/build.py

check:
	$(PYTHON) build/integrity.py

clean:
	rm -f dist/species.json dist/attributions.json dist/taxa-catalog.csv
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
