# Local MCP replay

For the contemporary study, see the [Datapoint tool contract and verified Codex run](modern-v2/workbench/README.md#local-mcp). The historical examples below retain their original defaults.

FrameBench owns the frozen inference, historical data and SQLite state. The connected AI client chooses tools and explains their outputs. The SDK and the application communicate over local stdio. Diagnostic logging goes to stderr. The server reads the committed archives and cached media without network access. An authenticated Codex session uses its normal model connection for reasoning.

## Connect Codex from a local checkout

Use the main environment from the [reviewer quickstart](../README.md#quickstart). From the same checkout and shell, install the separately locked SDK environment. Both environments use CPython 3.12.14 and the same locked NumPy and SciPy versions. The adapter adds the official MCP SDK and its transport dependencies while preserving the original research lock. [Integration lock](../integrations/mcp/uv.lock) · [Official MCP Python SDK](https://py.sdk.modelcontextprotocol.io/)

```sh
uv sync --locked --project integrations/mcp --python 3.12.14
integrations/mcp/.venv/bin/python scripts/check_mcp.py --discover-only
```

The second command starts a local stdio server and verifies its four tool schemas with a temporary run database. It works before acquiring media and requires no AI client login.

For an authenticated Codex client, use the per-session override that succeeded in the recorded demonstration. Run from the checkout root. The helper resolves the executable, server script and working directory, escapes them as TOML strings, and prints one argument. The shell's outer double quotes preserve spaces and quotes in the path. To replay the supplied agent prompt with both media references available, first install the [optional pack](video_pack.md).

```sh
codex exec --ephemeral -c "$(.venv/bin/python scripts/codex_mcp_config.py)" - < docs/mcp/demo-prompt.txt
```

The recorded session used Codex CLI `0.176.0-alpha.10`. On that installation, `codex mcp get framebench` alone did not list the project entry. The explicit override applies to one invocation and uses the client's existing login, trust and permissions. Running the agent command again creates a fresh decision. An engineer can inspect the resolved configuration locally without invoking a model:

```sh
codex -c "$(.venv/bin/python scripts/codex_mcp_config.py)" mcp get framebench --json
```

Other stdio clients can launch `integrations/mcp/.venv/bin/python scripts/mcp_server.py` with the checkout root as the working directory. Project-level discovery depends on the client and its trust configuration. Release archives omit automatic project registration. [Codex MCP configuration](https://developers.openai.com/codex/mcp/)

To open a newly created run, launch `.venv/bin/python scripts/workbench.py serve` and select **Run history**. The browser and MCP server share `experiments/runs/workbench/runs.sqlite3` by default. With custom storage or port, give both processes the same `--db` and set the adapter's `--review-port` to the workbench port. Review URLs in the archived trace refer to that original local run. A clean checkout starts with empty history. [Local workbench](http://127.0.0.1:8765) · [Recorded walkthrough](walkthrough.md)

## Tool contract

| Tool | Inputs | Returned evidence and local effect |
| --- | --- | --- |
| `list_benchmark_cases` | Optional case-insensitive prompt substring `search` (up to 256 characters), `complete_only` (default true), `cached_only`, `offset` and `limit` (1–20) | Read-only page of validation cases with original prompts, available generator IDs, complete-slate flag and selected-clip availability. Stable ID order, total matches and next offset support paging. |
| `create_run` | `request` with exactly one of `case_id` or `prompt` (up to 16,000 characters) | Commits a new immutable decision. Returns run ID, timestamp, mode, partition, policy status and rule, selected generators, ranking, scores, applicable conditional prediction, fingerprints and reveal state. Each repeated creation gets a new ID. |
| `get_run` | A persisted `run_id` | Reads the decision, current reveal state and selected media. An existing reveal also returns historical credit and its source. Reading a sealed decision leaves it sealed. |
| `reveal_benchmark_outcome` | A persisted `run_id` | Writes the first benchmark reveal and returns its saved historical assessment. Repeating yields the same recorded outcome and timestamp. A new prompt returns `no_recorded_outcome` and an empty clip list. |

For a switched choice, `p_a_preferred_given_decisive` pairs the named lexical generator A with fixed generator B and conditions on a decisive comparison. For a shared choice or unavailable fixed arm that field's enclosing `decisive_prediction` is null. Lexical scores order candidates. Blank and entirely out-of-vocabulary prompts retain the frozen intercept behavior. On a complete slate, each selected clip earns mean historical preference credit across 11 opponents, with win = 1, tie = 0.5 and loss = 0. Incomplete slates return null means, differences and opponent counts.

Media references carry the canonical ID, generator, selecting policies, availability and MIME type. Verified originals also include byte size, SHA-256, exact archive member and a loopback review URL tied to the saved run. A shared choice produces one reference. Missing clips, failed integrity checks and manually cached files outside the verified pack have explicit states and no verified review URL. The client receives metadata. The server performs no video decoding, download, generation or regeneration.

## Observed agent workflow

The installed Codex CLI `0.176.0-alpha.10` used the existing ChatGPT login and configured model `gpt-6.2-astra`. The fresh session issued four successful FrameBench calls in sequence. It found the Western cuisine case, saved run `c3e08bcddb72422ca6cb23b4cd89823c`, read both verified clip references while sealed, and separately requested the historical reveal. The predicted decisive win probability for minimax over kling1.5 was 53.46%. Observed mean credit was 0.9091 for minimax and 1.0000 for kling1.5. The caller used tool evidence without inspecting repository files or watching the clips. The trace contains selected fields from the actual client events and the explanation is the client's final message. [Prompt](mcp/demo-prompt.txt) · [Codex tool trace](mcp/codex-trace.json) · [Agent explanation](mcp/agent-explanation.md)

Routing v1 missed its registered primary objective. Its secondary selection gain remains uncertain. The test partition has already been evaluated. The six cached validation cases are curated historical illustrations. Interactive replay supplies no new performance estimate or visual-quality assessment.

## Reproduce the independent checks

```sh
integrations/mcp/.venv/bin/python -m unittest discover -s integrations/mcp/tests -q
integrations/mcp/.venv/bin/python scripts/check_mcp.py --browser
```

The first command uses synthetic data. The second launches the official SDK client and a stdio server subprocess against the verified archives with a temporary run database. It blocks outbound server connections, checks strict schemas, malformed requests, saved predictions, cold reads, repeat reveals, missing media and free-text runs. With `--browser`, isolated Chrome opens the SDK-created sealed run in **Run history** and creates a second decision via the UI. The still-connected SDK client reads that UI decision. Omit the flag for stdio-only verification. Browser verification uses the six-case clip pack and the Chrome setup from Phase 4B. These scripted checks are independent of the observed Codex workflow. [SDK verification record](mcp/protocol-verification.json) · [Clip pack guide](video_pack.md)

Phase 4C verification passed 63 core tests and three synthetic MCP contract tests. The SDK rejected 12 invalid requests. The existing parity check matched 47 complete validation rankings and eight archived switched-pair probabilities at absolute tolerance 1e−12. All ten original videos passed the offline Chrome playback check. All 63 frozen research fingerprints matched the Phase 4B inventory, including the root lockfile. The built wheel exposed the four MCP tools from a clean environment outside the checkout. [Frozen fingerprint inventory](workbench/verification.json)
