# FrameBench 0.1.0 · release verification

This historical receipt describes the original local playback demonstration. The current public-facing walkthrough uses metadata only. [Current demo](walkthrough.md) · [Current licensing](../THIRD_PARTY.md)

**Tested source revision** `c3438a197136ce04030b25109d75339d469b594f`. An independent local Git clone installed this candidate. Its directory name contained a space, an apostrophe and double quotes. Before installation it had no main environment, tool environment, MCP environment, CSV, processed data, media cache or run history. The follow-up commit records these checks and documents the tested local screenshot destination. Its changes are confined to documentation. [Reviewer setup](../README.md#quickstart) · [Release contents](release_notes.md)

## Environment and installation

Verified on macOS 27.0.1, arm64, CPython 3.12.14, uv 0.9.8, NumPy 2.5.5 and SciPy 1.18.1. The optional environment used the official MCP SDK 2.3.0 and Pydantic 2.14.4. The automation used Chrome 158.0.8127.37 and Node 24.21.0. Both Python environments were newly created in the candidate. The installers reused cached dependency wheels and built the editable local package from that checkout. Dependencies and lockfiles were preserved.

The following commands were exercised from the candidate root. The documented server command bound to loopback port 8765. Its default SQLite path was inside the disposable checkout.

```sh
python3.12 -m venv .tools
.tools/bin/python -m pip install 'uv==0.9.8'
export PATH="$PWD/.tools/bin:$PATH"
uv sync --locked --python 3.12.14 --extra routing --no-dev
.venv/bin/python scripts/workbench.py serve
```

With no raw CSV or clip cache, the HTTP library returned 47 complete validation slates and zero playable cases. Saving Western cuisine returned a sealed decision and two uncached media references. A newly started server recovered the same decision fields and sealed state. A separate POST revealed **1.0000** credit for fixed kling1.5 and **0.9091** for experimental minimax. Repeating the reveal and restarting again preserved the original decision and assessment. A free-text prompt returned `no_recorded_outcome`. The study view read the completed archive.

## MCP connection

```sh
uv sync --locked --project integrations/mcp --python 3.12.14
integrations/mcp/.venv/bin/python scripts/check_mcp.py --discover-only
codex -c "$(.venv/bin/python scripts/codex_mcp_config.py)" mcp get framebench --json
```

Discovery used a temporary DB and blocked outbound server connections. Codex CLI **0.177.1** parsed the portable override. The resolved executable, script and working directory all matched the quoted candidate path. An SDK client launched that command with a temporary DB and successfully listed the four tools and found the Western cuisine case before media installation. The historical agent evidence comes from an authenticated **0.176.0-alpha.10** session. The Phase 5 checks exercised the configuration and transport without invoking a model. [Connection guide](mcp.md) · [Genuine recorded tool calls](mcp/codex-trace.json)

## Data and research integrity

The candidate freshly retrieved the pinned metadata. It matched **8,127,072 bytes**, SHA-256 `5a5777a4c6880f52470787c4d5a9abad7f7d85c29a2a2d24333599246fc78b12`, 25,234 comparisons, 400 prompts and 12 models. Development preparation reproduced 21,840 train/validation rows and both frozen export hashes. The commands below verified inputs and regenerated development exports.

```sh
.venv/bin/python scripts/dataset.py acquire
.venv/bin/python scripts/verify_metadata.py data/raw/videogen-rewardbench.csv
.venv/bin/python scripts/dataset.py validate
.venv/bin/python scripts/dataset.py verify-split
.venv/bin/python scripts/dataset.py eda --scope development
.venv/bin/python scripts/baselines.py prepare
```

All **63** individual research digests matched the historical inventory and the pre-change checkout. The candidate verified 54 tracked files and nine independently reacquired or reconstructed inputs. SHA-256 of the sorted compact JSON digest map plus its trailing newline was `aa3a52a12ca3f361a0412e7822bd971627400842230d9c434e1f7f6ffde5ee22`. The original checkout's ten clip digests and SQLite file digest also matched their starting values (five decisions and four reveals). All inference used the existing frozen fits. [Research fingerprint inventory](workbench/verification.json)

## Acquisition and browser playback

A second disposable checkout started from `fd6d8f8` with an empty media cache. Its downloader, ZIP reader, selection and member manifests were byte-identical to the candidate. Its acquisition freshly retrieved the pinned pack. The new transfer journal recorded **91,781,312 archive response-body bytes across 197 ranges**, with zero bytes left reserved. Ten original MP4s occupied **91,277,184 bytes** across six validation cases. The publisher lists the complete archive at 13,419,145,962 bytes. Transfer accounting covers archive response bodies and excludes the separate publisher metadata request and HTTP headers.

After testing metadata-only replay, the candidate took just the ten verified originals from that disposable download. Each file matched the committed ID, size, CRC-32 and SHA-256. Candidate `acquire` used the verified-cache path. A separate invocation with outbound connections blocked confirmed zero network reads. The historical byte total printed by this cache-only invocation describes the receipt's acquisition. The measured fresh transfer above comes from the new journal.

```sh
.venv/bin/python scripts/video_pack.py acquire
.venv/bin/python scripts/video_pack.py verify
FRAMEBENCH_PLAYBACK_OUTPUT="$PWD/experiments/runs/playback-review" node scripts/check_video_playback.mjs
integrations/mcp/.venv/bin/python scripts/check_mcp.py --browser
```

The candidate browser check decoded and sought through all ten originals using HTTP 206 on loopback, exercised six cases across desktop and mobile viewport widths, kept cached and uncached states distinct, and reopened decisions after restart. External page requests were zero. New captures went to ignored local storage. The SDK/browser run restored a sealed MCP decision in the UI and read a new UI decision through MCP. It verified repeat reveals, two selected media references, incomplete slates and free-text runs, and rejected all 12 malformed or unsupported requests. [Media and transfer limits](video_pack.md) · [Tool contract](mcp.md)

## Regression and packaging checks

```sh
uv sync --locked --offline --python 3.12.14 --extra routing
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
integrations/mcp/.venv/bin/python -m unittest discover -s integrations/mcp/tests -q
.venv/bin/python scripts/check_workbench.py
deno fmt --check scripts/check_video_playback.mjs
git diff --check
uv build --offline --wheel
```

The candidate passed 63 core tests, three synthetic MCP tests, Ruff lint and formatting, and the JavaScript format check. The workbench matched 47 archived validation rankings and eight switched-pair probabilities to absolute tolerance 1e−12. It replayed favorable, unfavorable and unchanged examples, restored three revealed runs after restart and read all 13 archived test switches. These are integrity and application checks on the existing study.

A third virtual environment used `uv sync --locked --offline --extra routing --no-dev --no-install-project` with `UV_PROJECT_ENVIRONMENT` pointing outside the checkout. `uv pip install --offline --no-deps --python` installed the built wheel in that environment. From outside the repository, `python -I` imported the installed package, found the three bundled UI assets and restored both policies against the candidate's archived inputs.

A `git archive --format=tar.gz --prefix=framebench-0.1.0/` export of the candidate matched all 158 tracked file paths and contents. A separate extraction with no Git directory ran the reviewer installation and completed a CLI prediction, durable lookup and reveal with its own empty local history. The distribution review checked local Markdown links, inspected the genuine trace, and scanned paths and contents, including decompressed evidence, for credentials, signed delivery URLs and personal home paths. The source includes the edited review film. The original MP4 files, user database, environments and capture intermediates are excluded.

## Filmed demonstration and release status

Chrome recorded the actual Western cuisine replay against isolated storage. Both selected clips played through to their ends before the reveal. Chrome decoded 153 frames at 1920 × 1080 over 5.10 seconds for kling1.5 and 141 at 1280 × 720 over 5.64 seconds for minimax. The restored agent run in the history segment matches the archived run ID. The trace card presents selected fields from the recorded client session. Capture made zero external page requests.

FFmpeg 8.1.2 encoded the 2,364,520-byte review film. FFprobe reported exactly 90.000 seconds and 1,350 H.264 frames at 1280 × 800, plus AAC narration and English timed captions. Full audio/video decoding and visual inspection of the replay, trace, run history and final study frames passed. [Walkthrough and provenance](walkthrough.md)

This handoff was verified on one macOS arm64 machine. A cold installation on a machine with an empty dependency cache may need package registry access. Optional media acquisition requires the pinned host to support bounded byte ranges. At the time of that verification, the outstanding publication decisions were the project's own source license and the maintainer's public author name and email. Additional expenditure was **$0**. All release preparation and distribution artifacts remained local.
