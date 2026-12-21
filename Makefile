PYTHON ?= python3
.PHONY: check test format-check js browser sandbox

check: format-check js test

test:
	$(PYTHON) -B -m unittest discover
	$(PYTHON) -B evaluate.py

format-check:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

js:
	@for src in web/*.js tests/*.cjs; do node --check "$$src" || exit 1; done

browser:
	PYTHON="$(PYTHON)" node tests/browser.cjs

sandbox:
	$(PYTHON) -B -m research.sandbox
