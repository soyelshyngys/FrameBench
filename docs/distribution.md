# Distribution and reproducibility

## Interactive site and release verification

The [v0.3.0 website](https://soyelshyngys.github.io/FrameBench/) runs the historical word model in the browser and presents one recorded contemporary forecast. The [research report](../portfolio/site/report.md) describes the limits of the validation evidence. The site includes credited development aggregates, the already public historical fit, three historical examples with recorded credit, and original artwork. [Data sources and transformations](../portfolio/site/sources.txt) · [Terms](../THIRD_PARTY.md).

The public Python runtime remains at v0.2.0. The release adds research communication, scientific diagnostics and a browser interface. It leaves the frozen models, evaluation design and study conclusions unchanged. GitHub Pages serves only the 16 files under [portfolio/site](../portfolio/site/index.html), with an empty .nojekyll deployment marker. Never deploy the Python checkout or a local history database.

Run the verifier below before installing anything. It checks each local file against the current inventory, then reconstructs the earlier inventories in reverse order.

The `maintenance` entries in [DISTRIBUTION.json](../DISTRIBUTION.json) preserve the previous hashes for the README, this guide, two pieces of website copy, the verifier and its tests. The verifier checks those changes against the full inventory at commit `d313726` before checking the release. The model files, study results and original client transcripts are unchanged.

Run `node --test portfolio/historical.test.mjs` for browser-model unit tests. With the README preview server running, `node scripts/check_portfolio.mjs` exercises the static interface on macOS with Chrome and Node 24.

The pre-release Chrome regression covered eight routes at five widths. A separate macOS WKWebView smoke test covered desktop and phone widths. Firefox, the Safari application, physical phones and screen readers were not verified. Automated accessibility checks cannot certify accessibility. The optional private playback check initially failed a combined decoder assertion. The unchanged rerun passed ten clips across six validation cases. No individual cause was established. Neither online playback nor provider footage ships with this site.

## Original v0.2.0 distributions

Both archives are local source distributions for a POSIX shell. Verification used macOS 27.0.1 arm64 and CPython 3.12.14. Only the tested platform is claimed. The semantic environment has its own macOS arm64 lock. Install uv 0.9.8 first if needed. The clean checks used an existing uv executable and cached dependency wheels. A new machine may need network access for Python packages.

## Public repository checks

The public Git tree starts from the independently reviewed public-source archive, SHA-256 `d1ea7ef03fb076a8e58e84b329117c82655df97b47167bf687a4bfa6e0357a41`. It adds CI, an inventory checker and its tests, and updates the README and this guide. It also removes one blank line between imports in the Datapoint challenger CLI, preserving its Python syntax tree. The [file inventory](../DISTRIBUTION.json) records the three original hashes under `pre_publication`. All other original payloads must still match the reviewed release. The original source archive and the Git snapshot have different checksums.

From a **clean checkout**, before installing dependencies or starting the workbench, run

```sh
python3.12 -B scripts/check_public.py
uv sync --locked --python 3.12.14 --extra routing --extra figures
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m pytest -q -rs
.venv/bin/python scripts/check_workbench.py
```

The checker expects exactly the public files plus Git metadata. It scans decompressed historical evidence and ordinary files for common credential and identifier patterns. This complements manual review. For later checks with a local environment or run history, export the commit into a fresh directory first.

```sh
review=$(mktemp -d)
git archive HEAD | tar -x -C "$review"
python3.12 -B "$review/scripts/check_public.py"
```

The [CI workflow](../.github/workflows/ci.yml) also exercises public MCP over stdio. The two optional DuckDB CLI tests and the synthetic encoder test in the optional semantic environment skip if their tools are absent. No CI step provisions private inputs or reads contemporary reserved outcomes. A successful workflow run on GitHub is still required to establish hosted compatibility.

## Public source archive

From the directory containing the archives and checksum sidecars run

```sh
shasum -a 256 -c framebench-0.2.0-public-source.tar.gz.sha256
tar -xzf framebench-0.2.0-public-source.tar.gz
cd framebench-0.2.0-public-source
uv sync --locked --python 3.12.14 --extra routing --no-dev
.venv/bin/python scripts/workbench.py serve
```

Open [the workbench](http://127.0.0.1:8765). Historical inference uses both archived fits. Historical validation replay includes 47 complete slates and the completed test gallery remains read-only. No video is required. The public [validation summary](../experiments/workbench-v2/summaries.json) contains aggregate metrics, denominators, intervals and evidence hashes from the two modern studies. Missing private artifacts yield an availability message and an HTTP 503 on an attempted contemporary prediction. The public package supports neither contemporary inference nor source-data reconstruction of the full studies.

## Authorized research

These instructions apply only to the separate authorized research kit. The installer and private inputs are absent from the public Git tree. The second archive adds a local installer, its tests, the contemporary parity checker, a pinned encoder acquisition helper and its config. **Access to the dataset alone is insufficient.** The exact Phase 6F fit has no public download. Use only your own authorized local copy with permission to use the model and validation records. No access is conveyed by extracting this kit. Without those records use public mode. There is no substitute fit.

From the archive directory in a new shell, set `SOURCE` to the authorized workspace root containing these **already verified** inputs.

| Paths under that root | Purpose and authority |
| --- | --- |
| `experiments/modern-v2/datapoint/` | Eight records under the [source hash registry](../experiments/workbench-v2/sources.json). Inventory, split, development receipt, `baselines/fit.json` and `challengers/{freeze,encoder,predictions,validation}.json`. The split includes membership only for reserved prompts. No reserved ballots or predictions are needed. |
| `experiments/runs/modern-v2/datapoint-challengers/first/private_models.json` | Serialized lexical and semantic fits including vocabulary, IDF, PCA and coefficients. Freeze SHA-256 `3965b6ccc0e9a1276a37c09fe5c3287c038e36395bd5708ebc75599727e637f6`. |
| `data/modern-v2/minilm/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/` | Eight [upstream files](../configs/modern-v2/minilm.json) including tokenizer and safetensors, 91,336,289 bytes. Match all Phase 6F hashes. No cached prompt embeddings are needed. If absent, obtain those exact upstream files in the source workspace first. |
| `data/modern-v2/development/datapoint/validation_inputs.json` and `validation.jsonl` | Separately hashed text and aggregate votes. Only validation records are installed. See the alternative below if unavailable. |

```sh
shasum -a 256 -c framebench-0.2.0-authorized-research.tar.gz.sha256
tar -xzf framebench-0.2.0-authorized-research.tar.gz
cd framebench-0.2.0-authorized-research
uv sync --locked --python 3.12.14 --extra routing --no-dev
uv sync --locked --project research/semantic --python 3.12.14
.venv/bin/python scripts/provision.py --source "${SOURCE:?Set SOURCE to the authorized workspace}"
.venv/bin/python scripts/check_contemporary.py --runtime-only
.venv/bin/python scripts/workbench.py serve
```

**Publisher metadata alternative.** Review the [Datapoint AI gate](https://huggingface.co/datasets/datapointai/text-to-video-human-preferences-326k), agree personally if appropriate and wait for approval. Use the authorized Hub account to obtain only [prompts/train.parquet](https://huggingface.co/datasets/datapointai/text-to-video-human-preferences-326k/blob/49295b5d625c04480c92c33a2b4c502bf571110b/data/prompts/train.parquet) and [pairs/train.parquet](https://huggingface.co/datasets/datapointai/text-to-video-human-preferences-326k/blob/49295b5d625c04480c92c33a2b4c502bf571110b/data/pairs/train.parquet) under `data/` in a separate revision directory. Keep the path structure and set `METADATA` to that directory. With DuckDB CLI 1.5.5 on PATH, replace the provisioning command with

```sh
.venv/bin/python scripts/provision.py --source "$SOURCE" --metadata "$METADATA"
```

This path verifies the [pinned sizes and digests](../configs/modern-v2/sources.json), derives the train and validation projections in temporary storage using the original allowlists and copies only the two validated replay files. It still requires the frozen fit, records and encoder. No response table, test shard, user token, remote request or training command is part of provisioning. Keep provisioned trees and histories private. Use the original clean archives for any subsequent distribution review.

## Verify the installation

Run from a clean extracted root with the core installed. Append `--authorized` to the final command only after provisioning.

```sh
.venv/bin/python scripts/check_workbench.py
uv sync --locked --project integrations/mcp --python 3.12.14
integrations/mcp/.venv/bin/python -m unittest discover -s integrations/mcp/tests -q
integrations/mcp/.venv/bin/python scripts/check_install.py
```

These checks use temporary databases. The historical command checks frozen predictions and the completed study. The MCP client requests real decisions, restarts, retrieves state through HTTP and verifies reveal persistence. Authorized runtime parity checks 45 validation prompts × 91 pairs × 4 estimators to absolute tolerance 10⁻¹². The full `scripts/check_contemporary.py` without flags additionally needs the maintainer’s original research tree for 150 hashes and both aggregate projections.

## Maintainer build contract

The integration base is `47a33ec0c7ff89eabb48d4d877aa1218ac72c507`. In the full maintainer checkout, `.venv/bin/python scripts/release.py` consumes an exact reviewed path and digest list in `release/contents.json`. New files have no automatic path into a release. It checks input hashes, rejects links, scans for credential markers, writes deterministic tar members and compares the ordered regular-file contents byte for byte. `DISTRIBUTION.json` records file sizes, hashes and source hashes for transformations. The adjacent distribution index and sidecars cover the archives. Digests check integrity, not publisher authenticity.

The root research lock is a historical fingerprint. Release copies stamp only the local FrameBench and MCP environment versions in the two project/lock pairs. The original checkout keeps 0.1.0 metadata and the original dependency records intact. Archived closeout links to omitted private records become checkout-only labels. Original research documents and study results in the maintainer tree stay unchanged. Full study scripts requiring Git history, private input files or omitted research configs are maintainer tools. The Python wheel alone lacks the source-tree study archives.

See [third-party terms](../THIRD_PARTY.md), [architecture](architecture.md), [case study](case_study.md) and [portfolio drafts](portfolio.md).
