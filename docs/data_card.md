# VideoGen-RewardBench for prompt-conditioned routing

## Release and intended use

FrameBench uses the official CSV at revision `89761f427d55c9b84ec1d0899e250ae85678ceae`. The public release is an evaluation split derived from VideoGen-Eval clips with expert pairwise judgments. The publisher declares Apache-2.0. The original paper describes 420 prompts in Appendix H.1. This release contains 400 distinct prompt strings in 25,234 rows. Use the release digest to identify the population in any result. [Source inventory](../data/README.md) · [Paper](https://arxiv.org/html/2501.13918v2) · [Verified provenance](../reports/evidence/provenance.json)

At prediction time the available inputs are the prompt and eligible generator names. Human judgments describe the recorded clips. Media paths, FPS, frame counts and labels are reserved for auditing or post-generation work. Cost, inference time, per-rater votes, generation seeds and repeated draws within a prompt–model cell are unavailable.

## Schema and transformations

| Field or identity | Treatment |
| --- | --- |
| Raw CSV | SHA-256 verification precedes parsing on the same open file. Expect exactly the 13 named columns. A short, overfull or invalid record aborts processing with an error. Preserve the original bytes. Record numbers start at one after the header. |
| Model | Keep the source spelling and version strings, including case. All 12 are distinct identifiers. Each gets a namespaced model ID. No aliases were merged. |
| Clip | Use a relative POSIX MP4 path. Require a consistent model, positive finite FPS and positive integer frame count across appearances. A whole-valued decimal frame count is accepted. Clip identity is path-based. File content equivalence is unknown. |
| Prompt | Preserve the original Unicode string and its ID. NFKC normalization, case folding and whitespace normalization are used for leakage checks and grouping. Tokenization uses Unicode word runs. Quoted text and scripts remain in the source. |
| Row | Hash the 13 original field values in the fixed schema order. Append the occurrence ordinal for identical raw values and hash again. Reordering CSV records preserves the set of IDs. The physical record number retains the link to this exact source release. |
| Comparison | Hash the lexicographically sorted two clip IDs, independent of A/B ordering. Group observations by prompt ID and comparison ID for consensus. Reject a clip compared to itself. Keep different clips from the same model for inventory and exclude them from between-model estimates. |
| Canonical orientation | Sort the two sides by exact model string, then path. Swap the complete clip records together. Reverse `A` and `B` in **each** dimension on swap. Keep `same` and the empty string unchanged. The row ledger records the swap flag. |
| Label consensus | Within each prompt and unordered clip pair, use a single agreed nonmissing vote per dimension. An all-missing dimension stays empty. Disagreement among nonmissing votes produces JSON `null`. Both original annotations remain traceable. |
| Eligibility | Cross-model consensus in `A/B` enters the proposed primary endpoint. Cross-model `same` contributes half credit in descriptive wins and secondary utility. Missing and conflict contribute zero observations to that dimension's denominator. |

IDs use a namespace prefix and the first 96 bits of SHA-256 over a UTF-8 JSON array of strings with deterministic separators and a trailing newline. Namespaces keep prompts, clips, model identities, pairs, rows and groups distinct. Each group hashes its sorted member prompt IDs. The lineage contains `rows.jsonl`, `consensus.jsonl`, `clips.json` and `prompts.json`. Join on ID to recover the originating record, prompt, clips, raw orientation and dimension-specific exclusion. These full-size derivatives stay under `data/processed/`.

## Frozen evaluation population

Assign whole connected components using input text and shared clip identity. The manifest stores a partition and group for each prompt. The pinned CSV and row ledger determine every row's partition with a single prompt-ID join. The verifier checks every row, both clips and the unordered comparison identity. It also recomputes assignments and rejects a changed freeze. The split digest covers canonical JSON with its own checksum field omitted. [Frozen manifest](../experiments/rewardbench-v1/split.json) · [Grouping edges](../reports/evidence/group_edges.json)

The report-level inventory describes the full release. Use the development-only EDA command for later model choices. Sparse or missing edges contribute no inferred wins or losses. The full-slate cohort is selective, and historical generator versions restrict generalization. [Dataset audit](../reports/dataset_audit.md) · [Routing feasibility](../reports/routing_feasibility.md)
