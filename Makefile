PYTHON ?= python3
PIP = $(PYTHON) -m pip

.PHONY: test fuzz fixtures crosscheck eval-build eval-run eval-score lint typecheck

test:
	$(PYTHON) -m pytest -q

lint:
	ruff check src tests scripts eval
	ruff format --check src tests scripts eval

typecheck:
	mypy src

fuzz:
	$(PYTHON) scripts/fuzz.py --iterations 500 --seed 1234

fixtures:
	$(PYTHON) scripts/make_fixtures.py

crosscheck:
	$(PYTHON) scripts/crosscheck_dcmdump.py --report docs/crosscheck.md

eval-build:
	docker build -f eval/Dockerfile -t dicomdiag-eval .

# Usage: make eval-run MODEL=provider/model CONDITION=tools OUT=eval/results/run.jsonl
MODEL ?=
CONDITION ?= tools
OUT ?= eval/results/run.jsonl
eval-run:
	$(PYTHON) eval/run_docker_eval.py --model $(MODEL) --condition $(CONDITION) --out $(OUT)

eval-score:
	$(PYTHON) eval/score.py eval/results/*.jsonl --out docs/evaluation.md
