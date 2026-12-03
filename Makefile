PY ?= .venv/bin/python
CONFIG ?= none
SUITE ?= workspace
OUT ?= runs/$(CONFIG)_$(SUITE).jsonl
ARGS ?=

.PHONY: help setup test test-all lint eval innate-replay demo-attack demo-replay dashboard report \
        validate-cases make-provision make-test make-teardown hooks

help:
	@echo "make setup | test | test-all | lint | eval CONFIG=<cfg> SUITE=<suite> ARGS='...' | innate-replay"
	@echo "make demo-attack | demo-replay | dashboard | report | validate-cases | make-provision | make-test | make-teardown"

setup:
	uv sync
	$(MAKE) hooks

hooks:
	cp scripts/pre-commit.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

test:            ## fast offline suite (no LLM calls)
	$(PY) -m pytest -q -m "not live and not slow"

test-all:        ## includes slow deterministic AgentDojo replays
	$(PY) -m pytest -q -m "not live"

lint:
	$(PY) -m ruff check immunenet evals integrations tests scripts

eval:            ## e.g. make eval CONFIG=immunenet_full SUITE=workspace ARGS="--pairs-file runs/sample_pairs.json"
	$(PY) -m evals.runner --config $(CONFIG) --suite $(SUITE) --out $(OUT) $(ARGS)

innate-replay:   ## deterministic: AgentDojo ground truth through the innate policy
	$(PY) -m evals.innate_replay workspace slack

demo-attack:     ## live: security-code exfil walkthrough on none / central_monitor / immunenet_full
	$(PY) -m scripts.demo_attack --live

demo-replay:     ## offline: replays the canned logs in runs/demo_replay/
	$(PY) -m scripts.demo_attack --replay

dashboard:
	$(PY) -m scripts.build_dashboard && echo "open dashboard/index.html"

report:
	$(PY) -m evals.report runs/sweep_*.jsonl --out docs/RESULTS_TABLES.md --plots

validate-cases:
	$(PY) -m evals.case_schema validate evals/cases

make-provision:
	$(PY) -m integrations.make.provision

make-test:
	$(PY) -m integrations.make.roundtrip

make-teardown:
	$(PY) -m integrations.make.teardown
