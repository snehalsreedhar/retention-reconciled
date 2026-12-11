# Retention, Reconciled: one command from converted parquet to every number and figure.
#
#   make setup     install pinned versions (requirements-lock.txt)
#   make data      download the dump and convert it to parquet (once; ~76 GB on disk)
#   make all       parquet -> newcomer tables -> stage 1-3 numbers and figures
#   make verify    check the rerun reproduces the committed numbers
#
# Each step is a file target, so `make all` reruns only what changed upstream.
# `make -B all` forces everything. Cached results live in cache/ (`make clean-cache`).
# On Windows without make, run the python -m commands below in order.

PY ?= python
SITES := stackoverflow ru_stackoverflow math mathoverflow
NEWCOMERS := $(foreach s,$(SITES),data/parquet/$(s)/newcomers.parquet)
NEWCOMERS_ARGS ?=   # e.g. --memory-limit 6GB on a small machine

STAGE1 := reports/figures/stage1_raw_retention_by_cohort.png
STAGE2 := reports/stage2/summary.json
STAGE3 := reports/stage3/robustness.csv
HEADLINE := reports/figures/headline.png

.PHONY: all setup data newcomers stage1 curve composition verify check test lint clean-cache

all: $(STAGE1) $(STAGE2) $(STAGE3) $(HEADLINE)

setup:
	$(PY) -m pip install -c requirements-lock.txt -e ".[dev]"

data:
	$(PY) -m retention.download
	$(PY) -m retention.convert

# stage 1: one row per newcomer per site. "No rule to make target .../posts_slim.parquet"
# means the dump hasn't been converted yet: run `make data` first.
data/parquet/%/newcomers.parquet: data/parquet/%/posts_slim.parquet sql/newcomers.sql \
		src/retention/newcomers.py src/retention/config.py
	$(PY) -m retention.newcomers --sites $* $(NEWCOMERS_ARGS)

$(STAGE1): $(NEWCOMERS) sql/raw_retention_by_cohort.sql src/retention/figures.py
	$(PY) -m retention.figures stage1

# stage 2: specification curve (refuses to run before the grid-v1 tag; caches in cache/stage2)
$(STAGE2): $(NEWCOMERS) sql/cohort_panel.sql src/retention/spec.py src/retention/curve.py
	$(PY) -m retention.curve

# stage 3: decomposition and robustness (bootstrap draws cached in cache/stage3)
$(STAGE3): $(NEWCOMERS) $(STAGE2) sql/arrival_features.sql src/retention/composition.py \
		src/retention/reweight.py
	$(PY) -m retention.composition all

# README's first figure: published raw drops vs the effect vs composition
$(HEADLINE): $(STAGE2) $(STAGE3) src/retention/figures.py
	$(PY) -m retention.figures headline

newcomers: $(NEWCOMERS)
stage1: $(STAGE1)
curve: $(STAGE2)
composition: $(STAGE3)

verify:
	$(PY) -m retention.verify

check:
	$(PY) -m retention.checks

test:
	$(PY) -m pytest -q

lint:
	ruff check . && ruff format --check .

clean-cache:
	rm -rf cache/
