# Working on FrameBench

FrameBench studies whether prompt-conditioned routing predicts human video preferences on unseen prompts. Use the [research plan](docs/research_plan.md) for the estimand, comparison methods and evaluation protocol. The [roadmap](docs/roadmap.md) gives the milestone boundaries.

## Constraints

- The total financial budget is $0. Use local CPU by default. Free Kaggle or Colab compute is optional for a later experiment. Paid APIs, credits, subscriptions and paid infrastructure are outside scope.
- Keep work local. Obtain explicit authorization before publishing a repository, uploading data or artifacts, or sending anything to an external service. Fetching an appropriately licensed public input for the task is allowed. Check actual file availability, terms and provenance before adopting a dataset, model or checkpoint.
- Keep raw inputs immutable and outside Git. Record the upstream revision, license, byte checksum and retrieval instructions. Update the config and document the reason when a snapshot changes.

## Research integrity

- Label each result as offline replay, simulation or live inference. Give simulated quantities explicit assumptions and units. Store unknown costs, latency and outcomes as missing. Report measurements only from an identified run.
- Use the frozen Phase 2 prompt groups and train/validation/test manifest. Run the split verifier before fitting. Learn preprocessing and baselines on training groups, select on validation, and reserve test groups for the planned readout. Use the development EDA command for model selection.
- Preserve side orientation, ties, missingness and coverage through transformations. Compare against strong prompt-independent baselines. Report group-level uncertainty, failures, negative results and limits of generalization.
- Use explicit local random generators, stable input ordering and the configured seed. Record code revision and dirty state, lockfile hash, data and split hashes, config, seed, command, hardware and execution mode with each experiment. Keep raw run output under `experiments/runs/` and review findings before including them in `reports/`.

## Development workflow

1. Inspect the working tree and read the relevant decision records. Preserve existing user changes. Implement the smallest end-to-end change for the active milestone.
2. Keep importable code in `src/framebench/` and command adapters in `scripts/`. Add type hints. Prefer standard-library data structures and local files until measured needs justify a dependency or service. Emit structured records with event names at process boundaries. Keep imports free of logging setup, network access and other side effects.
3. Use the pinned Python version and `uv sync --locked` as described in the [README](README.md). Change dependencies deliberately in `pyproject.toml`, regenerate `uv.lock` and verify a locked install. Keep development tooling outside runtime dependencies.
4. Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .` and `uv run --locked pytest -q`. Tests must run offline with synthetic fixtures and without model weights, video files or private data. Cover orientation, group isolation and deterministic replay when those capabilities are added.
5. Exercise the normal command on the intended input. For packaging changes, build a wheel and test importing it in a clean environment outside the checkout. Report the commands, outcomes and anything still unverified. Record durable architectural choices under `docs/decisions/`.
