# Local offline workbench

Choose a study in the header. See the [contemporary workbench guide](modern-v2/workbench/README.md) for Datapoint and Rapidata. The following describes historical routing v1.

The application replays completed research at commit `6efea56`. It compares the training-selected fixed generator with the experimental lexical router. The study view reads the final test archive. A new-prompt run performs CPU inference using the original vocabulary, IDF and generator coefficients.

## Application boundary

The CLI, loopback HTTP adapter and local MCP server call the shared workbench operations. The MCP decision tool invokes `decide`. Its separate reveal tool accepts the returned run ID. The browser and MCP client share run history. [Shared operations](../src/framebench/workbench/service.py) · [HTTP adapter](../src/framebench/workbench/http.py) · [MCP adapter and setup](mcp.md)

The small checked-in catalog contains the 58 validation prompts, candidate and clip IDs, group membership, complete-slate eligibility, and the 56 completed-study prompt texts. It contains no judgment values, hindsight choices or preference credits. Stable prompt ID order determines the default browser order. Eligibility matches the frozen Phase 3A complete-slate population. Its source references, catalog digest and lineage digests are recorded in the manifest. A checkout containing the catalog and research archives can run the application without the raw CSV, development exports or videos. The local lineage is needed only to rebuild the catalog. [Catalog builder](../scripts/prepare_workbench.py) · [Catalog manifest](../experiments/workbench-v1/manifest.json)

## Decision and reveal

1. The application verifies the fit artifacts and restores the existing `Router`. It derives recommendations from the prompt and available historical candidate IDs using the original transform, generator scores, conditional pairwise probability and lexicographic tie-break. Blank and entirely out-of-vocabulary text use the fitted lexical intercepts. An unavailable fixed arm is recorded explicitly.
2. `POST /api/runs` takes exactly one of `case_id` or `prompt`. It commits an immutable decision to SQLite, then returns the run ID, UTC time, mode, candidates, both choices, ranked scores, feature coverage and research fingerprints. A switched choice includes the conditional probability for the chosen lexical arm against the fixed arm. Each submitted decision creates a new run.
3. `POST /api/runs/{id}/reveal` accepts an empty JSON object. It retrieves the saved decision before reading the verified Phase 3A slate observation. The original `complete_slates` scorer produced these archived credits. Each compares one clip against its 11 opponents with half credit for ties. Incomplete slates have no complete-slate utility. A new-prompt run returns its explicit no-outcome status without looking up benchmark judgments.
4. The separate one-to-one reveal row stores the historical values and result provenance. Concurrent or repeated reveals return the persisted record. Same-generator choices refer to one recorded clip. The reveal demonstrates application sequencing on previously studied data.

The local database is `experiments/runs/workbench/runs.sqlite3`, outside Git and the research outputs. The two tables use a unique run ID and a foreign key. Each request opens a short-lived connection. A restarted process can retrieve both stages using the same database. Run history may contain user-entered prompts and stays local.

## Read-only study and optional media

`GET /api/study` serves archived primary, secondary and supporting estimates and all changed selections. `GET /api/study/{prompt_id}` serves the sealed prediction, ranking and pair probabilities for that test prompt. Neither endpoint recomputes an evaluation. Benchmark replay accepts validation case IDs only.

After the decision commits, `GET /api/runs/{id}/media` resolves its two selections to canonical clip IDs. A shared choice produces one item. Each playable item gives a local URL, its historical generator and the policy or policies that selected it. Originals in the verified pack also include their member paths, CRCs, hashes and source attribution. The response is available while judgments are sealed. Revealing credit leaves the players and decision intact.

The availability filter lists case IDs for which all selected clips can play. It uses the frozen choices and local file availability. The complete library stays browsable, and the count reflects both text and availability filters. The media route requires an existing run that selected the clip, rejects unknown IDs and symlinked files, supports byte ranges, and streams from `data/cache/clips/<clip_id>.mp4`. Files in the pack are checked against the original receipt before serving. An absent or corrupt original has an explicit state. Locally supplied catalog-mapped MP4s outside the pack retain the existing manual playback convention. New prompts have no historical clip mapping. [Acquisition and offline walkthrough](video_pack.md)

## Verification

Run `.venv/bin/python scripts/check_workbench.py` to exercise the CLI, actual loopback HTTP requests, restart persistence, all archived test switches, and full-slate validation ranking agreement. Its database is temporary. Synthetic pytest fixtures cover tie credit, missing edges, unknown arms, unavailable fixed generators, empty vectors, reveal idempotence and local media transport.

The browser was exercised at desktop and 390-pixel widths in headless Chrome. Screenshots show the decision before reveal, a switch that lost observed credit, and the completed study. [Saved decision](workbench/saved-decision.png) · [Unfavorable switch](workbench/revealed-loss.png) · [Final study](workbench/completed-study.png) · [Verification record](workbench/verification.json)
