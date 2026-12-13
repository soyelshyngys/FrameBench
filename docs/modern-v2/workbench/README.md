# Contemporary workbench · v0.2.0

Start with the [installation modes](../../distribution.md). The prediction and replay instructions below require authorized local assets. Launch from the repository root.

```sh
.venv/bin/python scripts/workbench.py serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The historical study opens by default. The **Study** menu changes the active library, interpretation and history view. The [closeout](../../../reports/modern-v2/closeout.md) explains why neither contemporary study advanced.

1. **Historical routing v1** keeps its original cases, clip playback, decisive probabilities, recorded tie credit and completed test study.
2. **Datapoint · Contemporary** opens New prompt. Pick TF-IDF or MiniLM, enter text and select **Predict and save decision**. Compare the training-selected Seedance 2.5 reference with the experimental selection. Change the ranking view or either generator in the matchup to inspect forecasts without modifying the saved decision. Change policy to create a fresh run.
3. In **Benchmark replay**, choose one of the 45 authorized complete Datapoint validation cases. Save first, then choose **Reveal recorded judgments**. There are no contemporary videos. The displayed observation is the original mean raw vote share across 13 opponents, including 5–5 splits. The difference is experimental minus fixed. No outcome is attached to free text, even if it happens to match a benchmark prompt.
4. **Rapidata · Results only** presents aggregate alignment results. No case library or recommendation endpoint is enabled for that study.

[Desktop recommendation](recommendation.png) · [Mobile matchup](mobile.png) · [Datapoint results](study.png)

## Prediction contract

The cohort is the 14 raw IDs in the pinned split. An experimental ranking averages forecasts against all 13 opponents and breaks exact ties by ascending raw ID. Every probability estimates a judge's preference for A over B under the benchmark question. Reversing the order complements that probability. These are forecasts of relative votes, without claims about absolute quality, generation success, current providers or speed. The fixed policy supplies a selection only. The mean forecast for a generator and its probability against a particular opponent can differ.

The [shared core](../../../src/framebench/workbench/contemporary.py) verifies immutable sources, loads the Phase 6E head-to-head and Bradley–Terry parameters and uses the Phase 6F transform and ranking functions. It loads the original coefficient bundle, vocabulary, IDF, PCA mean and axes without fitting. Lexical zero-feature inputs retain the fitted intercepts. Blank contemporary prompts are rejected. A semantic run includes all four sets of 91 probabilities. A lexical run omits MiniLM to keep it independent of the optional environment.

- The core uses the existing locked routing environment. For a local reinstall use `uv sync --locked --extra routing`. MCP has its own environment under `integrations/mcp`.
- The private model bundle must already exist at `experiments/runs/modern-v2/datapoint-challengers/first/private_models.json`. Its required SHA-256 is in the locally provisioned `experiments/modern-v2/datapoint/challengers/freeze.json`. An absent or modified model disables contemporary prediction. No attempt is made to regenerate it.
- For MiniLM, the optional `research/semantic/.venv` uses the existing macOS arm64 lock. Install that environment with `uv sync --locked --project research/semantic` if needed. The [pinned snapshot](../../../configs/modern-v2/minilm.json) must already be in `data/modern-v2/minilm/<revision>`. The application verifies the worker, lock and local artifacts. The worker receives text via stdin, uses CPU evaluation, right truncation at 256 tokens, masked mean pooling, 384-vector normalization and the frozen 16-component projection. Runtime failures are explicit and never switch policy. This design starts a fresh local worker for each semantic request.
- Replay additionally requires the verified `validation_inputs.json` and `validation.jsonl` in `data/modern-v2/development/datapoint`. The catalog uses only the input file and the frozen allowlist. The reveal operation reads the vote export only after loading an existing sealed decision, rechecks the fingerprint and complete graph, and stores the assessment. Missing votes block reveal. No publisher shards or test exports are required.
- Both adapters share the existing SQLite decisions and reveals tables. New records include study, policy, registry fingerprint, original text, model provenance, predictions, rankings, selection and time. Run ID joins the append-only reveal. Older records with no study key are treated as historical. New-prompt state is derived from mode. The default file remains `experiments/runs/workbench/runs.sqlite3`. Use matching `--db` paths for a separate local review.

## CLI and HTTP

```sh
.venv/bin/python scripts/workbench.py cases --study datapoint
.venv/bin/python scripts/workbench.py predict --study datapoint --policy semantic --prompt 'A red canoe crosses a lake.'
.venv/bin/python scripts/workbench.py predict --study datapoint --policy lexical --case-id mot-024
```

The existing `get RUN_ID`, `reveal RUN_ID` and `history` commands work across studies. Local HTTP uses GET `/api/datapoint/status`, `/api/datapoint/cases` and `/api/{datapoint|rapidata}/study`. POST `/api/runs` accepts the inner MCP request below. GET `/api/runs/{id}` and POST `/api/runs/{id}/reveal` accept a saved ID. The mobile and desktop views use those same operations.

## Local MCP

The [historical four-tool contract](../../mcp.md) remains available. Omitting study and policy retains v1. The additive Datapoint contract is as follows.

| Tool | Datapoint behavior |
| --- | --- |
| `list_benchmark_cases` | Set `study` to `datapoint` for local validation cases. Existing search and pagination apply. No cached clip references. Only use a client authorized to receive benchmark text. |
| `create_run` | Inside `request`, explicitly supply `study` = `datapoint`, `policy` = `lexical` or `semantic`, and exactly one of `prompt` or `case_id`. Creates an immutable decision. No automatic fallback. |
| `get_run` | A saved `run_id` returns the study, requested policy, original text, fixed and experimental choices, ranking, predicted mean shares, forecasts against fixed, limitations, provenance and any previous reveal. |
| `reveal_benchmark_outcome` | For a saved validation run, returns `recorded_vote_shares`. Repeated calls retain the first reveal. New text remains `no_recorded_outcome`. |

For example, send this to `create_run`.

```json
{"request":{"study":"datapoint","policy":"semantic","prompt":"A red canoe crosses a lake."}}
```

The historical `decisive_prediction` is null for Datapoint. The `lexical` fields always describe TF-IDF. Use `experimental`, `ranking` and `mean_predicted_vote_shares` for the explicitly requested policy. `probability_against_fixed` is keyed by estimator and candidate ID. The fixed choice has no self-match. Contemporary runs always return empty clip lists.

### Observed authenticated client

Codex CLI 0.177.3 used its existing ChatGPT login, ephemeral mode, a per-session stdio override and an isolated database. It called `create_run` and `get_run` successfully for the [original synthetic prompt](demo-prompt.txt). The [projected events](codex-trace.json) were checked against the saved SQLite decision. Both choices were `seedance-2.5`, followed in the experimental ranking by `gemini-omni-1.1-flash` and `wan-3.0`. The [actual final message](agent-response.md) explains the limitations. No benchmark listing, outcome reveal, generation or video inspection was performed by this agent. The demo ID belongs to its isolated database.

To run a new demonstration with the current checkout and an existing authenticated ChatGPT session, use the [MCP environment instructions](../../mcp.md) and this local override. The Codex client uses its normal model connection. FrameBench stays local. Keep gated material out of the prompt and tool calls to a connected service.

```sh
ROOT="$PWD"
DB="$ROOT/experiments/runs/modern-v2/integration/codex.sqlite3"
env -u OPENAI_API_KEY -u CODEX_API_KEY codex exec --ephemeral --json --ignore-user-config --sandbox read-only \
  -c "mcp_servers.framebench={command=\"$ROOT/integrations/mcp/.venv/bin/python\",args=[\"$ROOT/scripts/mcp_server.py\",\"--db\",\"$DB\"],cwd=\"$ROOT\"}" \
  - < docs/modern-v2/workbench/demo-prompt.txt
```

## Full maintainer checkout checks

```sh
uv run --locked --offline --extra routing --extra figures ruff check .
uv run --locked --offline --extra routing --extra figures ruff format --check .
uv run --locked --offline --extra routing --extra figures pytest -q
.venv/bin/python scripts/check_contemporary.py
.venv/bin/python scripts/check_workbench.py
integrations/mcp/.venv/bin/python -m unittest discover -s integrations/mcp/tests -q
integrations/mcp/.venv/bin/python scripts/check_mcp.py --browser
.venv/bin/python scripts/video_pack.py verify
node scripts/check_video_playback.mjs
```

The parity command needs the verified private assets. It compares 45 × 91 × 4 forecasts and replays the three saved semantic switches in temporary storage. The offline unit suite uses synthetic inputs. In a fresh headless Chrome profile with external requests blocked, we exercised the study menu, synthetic prompt, ranking and pair selectors, history, a separate metadata reveal, both contemporary results views and return to v1. We inspected captures at 1360 and 390 pixels. The independent historical playback check verified decoding, time advancement, seeking and byte ranges. See the [verification record](verification.json).

## Distribution boundary

The [release guide](../../distribution.md) supersedes the integration-stage packaging notes. Public archives expose both aggregate validation summaries and historical replay. The authorized kit adds private asset verification and installation tools. Its scope and the separate upstream licenses are documented in [third-party terms](../../../THIRD_PARTY.md).
