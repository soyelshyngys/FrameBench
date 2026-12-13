# Roadmap

| Milestone | Deliverable | Exit evidence |
| --- | --- | --- |
| 0 · Initialize · complete | CPU environment, pinned source, verifier and protocol | Locked install, wheel import, Ruff, offline tests and checksum verification |
| 1 · Establish the cohort · complete | Deterministic CSV canonicalization, duplicate/conflict audit, candidate coverage and grouped development/test manifests | Reproducible hashes, per-dimension exclusion counts, zero cross-split prompt-group and clip overlap, side-swap tests |
| 2 · Establish baselines · complete | Random expectation, global win rate, head-to-head prior and Bradley–Terry | Training-only fits, validation predictions, paired group uncertainty, tie-aware reference and fixed-generator slate utility |
| 3B · Test lexical routing · validation complete | Sparse prompt-by-generator challenger and matched identity ablation | Paired validation estimates, complete-slate decisions and identical CPU replays |
| 3C · Close routing v1 · complete | Frozen predictors scored once on the existing reserved groups, with deterministic replay | Pre-outcome prediction commit, paired test intervals, complete-slate influence and independent verification |
| 4A · Offline workbench · complete | Local case replay, new-prompt inference, and read-only completed-study results | Immutable saved decisions, separate reveals, archived ranking agreement, browser and restart checks |
| 4B · Historical clip playback · complete | Small verified pack of complete validation cases, played from the local cache between decision and reveal | Per-member acquisition receipts, real browser decoding and seeking, offline playback and restart checks |
| 4C · Local MCP interface · complete | Four stdio tools backed by the same frozen policies, clip cache and SQLite runs | SDK subprocess checks, two-way browser history verification and an authenticated Codex replay |
| 5 · First portfolio release · prepared locally | Reviewer quickstart, technical case study, filmed replay and source distribution inventory | Clean-checkout verification, preserved research fingerprints and local release notes |
| 6A–H · Contemporary research and integration · closed | Rapidata pilot, Datapoint baselines and challengers, authorized local workbench and MCP | [Development closeout](../reports/modern-v2/closeout.md), both reserves closed |
| 6I · 0.2.0 · prepared locally | Public historical replay and aggregate views, separate authorized setup kit | [Distribution guide](distribution.md), isolated installation checks and byte inventories |

Phase 2 produced the [frozen split](../experiments/rewardbench-v1/split.json) and [verified audit](../reports/dataset_audit.md). Phase 3A produced [identity-only validation references](../reports/baseline_results.md) and a [training-selected fixed generator](../reports/fixed_generator_selection.md). Phase 3B measured lower primary group-macro accuracy and higher secondary selection utility on complete validation slates. Nine switches produced the utility gain. Phase 3C closed the v1 experiment. Its primary accuracy gain fell below the registered two-point target. The secondary mean utility gain remained positive and its interval crossed zero. An offline demonstration can show fixed and lexical choices side by side against recorded judgments. This test partition has been evaluated for v1. [Locked test readout](../reports/routing_v1_readout.md) [Pairwise experiment](../reports/prompt_conditioned_results.md) · [Slate selection](../reports/prompt_conditioned_selection.md)

Phase 4A exposes the frozen policies through a shared CLI and local web application. The workbench replays validation examples and keeps the final test study read-only. [Workbench guide](workbench.md)

Phase 4B adds offline playback for six illustrative validation cases. The clip pack carries the pinned source, exact archive paths and verified original hashes. The registered routing v1 findings remain the research readout. [Clip pack guide](video_pack.md)

Phase 4C verified the distinction between a predicted decisive matchup and observed slate credit through a real Codex tool sequence. [MCP walkthrough](mcp.md)

Phase 5 provides a [reviewer quickstart](../README.md#quickstart), an [edited replay](walkthrough.md) and [local release notes](release_notes.md). Independent prompts and repeated generation seeds are candidates for a new study. Live generation providers, automated video assessment and retry policies would require separate evaluation, versioned outputs and measured costs and latency.
