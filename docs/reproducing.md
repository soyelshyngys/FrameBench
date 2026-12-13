# Reproducing the archived research

Run the commands in this guide from the repository root after the [reviewer setup](../README.md#quickstart). Frozen inference and portfolio review use the committed fits directly. The research commands below are for rebuilding the historical experiments. Checks that consult earlier Git commits require a checkout with the original history.

## Verify the research input

With the official CSV at `data/raw/videogen-rewardbench.csv`, run:

```sh
uv run --locked python scripts/verify_metadata.py data/raw/videogen-rewardbench.csv
```

The verifier checks SHA-256 before parsing and emits a single JSON record with the row count, distinct raw prompt strings, model count, and raw overall-label frequencies. An empty string represents a missing label. [Metadata source and retrieval](../data/README.md)

## Reproduce the dataset audit

Install the optional plotting dependencies once and run the offline audit from the repository root. The acquisition step verifies an existing file or retrieves only the pinned CSV on a fresh checkout.

```sh
uv sync --locked --extra figures
.venv/bin/python scripts/dataset.py acquire
.venv/bin/python scripts/dataset.py run --figures
.venv/bin/python scripts/dataset.py verify-split
.venv/bin/python scripts/dataset.py eda --scope development
.venv/bin/python scripts/check_reproducibility.py
```

`validate` writes row-level lineage and provenance, `split` freezes or verifies the assignment, and `verify-split` recomputes it and checks every identity intersection. `run` reproduces the release-wide inventory. `eda` defaults to train and validation. The `--figures` flag renders nine vector PDFs. Local derivatives go under `data/processed/rewardbench/`. Compare their digests with the [reproduction record](../reports/evidence/reproduction.json). Use a separate `--output` and `--frozen` path to reproduce the freeze from scratch.

Read the [data card](data_card.md), [dataset audit and figures](../reports/dataset_audit.md), [routing feasibility assessment](../reports/routing_feasibility.md) and [VidRouteBench investigation](../reports/vidroutebench_assessment.md). The Phase 2 evidence supports a pairwise evaluation between known generators on unseen prompt groups.

## Reproduce the Phase 3A baselines

With the existing Phase 2 lineage and development inventory on disk, these commands prepare two hash-pinned Overall exports and run the frozen validation experiment. Preparation checks the original source digest and restricts label decoding to development IDs. Fitting reads the training export. Evaluation reads the validation export.

```sh
uv sync --locked --extra baselines --extra figures
.venv/bin/python scripts/baselines.py prepare
.venv/bin/python scripts/baselines.py account
.venv/bin/python scripts/baselines.py run --figures
.venv/bin/python scripts/baselines.py predict --model head_to_head --candidates gen3 kling1.5
```

Use `fit` and `evaluate` separately to reproduce from serialized parameters. The default run directory is `experiments/runs/phase3a/`. The reviewed [pairwise results](../reports/baseline_results.md), [fixed-generator selection report](../reports/fixed_generator_selection.md), [frozen protocol](phase3a_protocol.md) and [machine-readable results](../reports/evidence/phase3a/results.json) identify the population and weighting of each result.

## Reproduce the Phase 3B lexical experiment

Use the frozen Phase 2 lineage, the two Phase 3A development exports, and the saved Phase 3A references in this Git checkout. The procedural entry points are `fit`, `evaluate`, and `run`. Evaluation verifies the saved fit fingerprints and writes selections before joining validation outcomes.

```sh
uv sync --locked --extra routing --extra figures
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
PYTHONHASHSEED=37 .venv/bin/python scripts/routing.py run --figures --out experiments/runs/phase3b-first
PYTHONHASHSEED=128 .venv/bin/python scripts/routing.py run --figures --out experiments/runs/phase3b-replay
.venv/bin/python scripts/verify_routing_replay.py experiments/runs/phase3b-first experiments/runs/phase3b-replay --output experiments/runs/phase3b-check.json
```

The study fixes one lexical representation and selects regularization inside five training-only group folds. Each archived validation prediction aligns to the same decisive comparison as its Phase 3A references. Phase 3C subsequently evaluated the reserved test partition with these frozen predictors. [Pre-fit protocol](phase3b_protocol.md) · [Replay verification](../reports/evidence/phase3b/reproduction.json)

## Reproduce the routing v1 final readout

Use the existing pinned metadata and Phase 2 lineage with the archived Phase 3A and 3B fits. The checkout includes the committed preflight, prediction freeze, and test results. The following commands verify or replay that same readout. Run from the repository root after the locked routing and figures extras are installed.

```sh
.venv/bin/python scripts/readout.py preflight
.venv/bin/python scripts/readout.py freeze
.venv/bin/python scripts/readout.py score
.venv/bin/python scripts/readout.py verify
```

The archived grid contains all 66 matchup predictions per prompt for each predictor. The scorer checks the committed grid digest before reading test consensus. Independent verification reads saved predictions and observed edges. The test partition has now been evaluated for routing v1. Original development-only training guards remain in force. [Readout protocol](phase3c_protocol.md) · [Input fingerprints](../reports/evidence/phase3c/inputs.json) · [Replay receipt](../reports/evidence/phase3c/reproduction.json)
