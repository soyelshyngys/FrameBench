# VideoGen-RewardBench dataset audit

**All-data descriptive inventory, 2026-12-11.** The 8,127,072-byte release yielded 25,234 raw judgments involving 4,691 distinct clip paths, 25,233 unordered clip pairs, 400 verbatim prompts and 12 named generators. Every comparison is cross-model. All statistics below derive from the pinned CSV and the frozen grouping rules. [Machine-readable audit](evidence/audit.json) · [Provenance and input checksum](evidence/provenance.json)

## Coverage and representation

There are 4,691 observed model–prompt cells out of 4,800 possible cells. Each observed cell has exactly one clip. Rows per prompt range from 15 to 66, with a median of 66 and a mean of 63.085. The numbers of prompts with 6, 7, 9, 10, 11 and 12 candidates are respectively 1, 1, 9, 16, 39 and 334. The full input-only per-prompt table includes video counts for each present generator. An absent key indicates no observed clip. [Per-prompt inventory](evidence/prompt_inventory.json) · [Comparison counts](figures/comparisons_per_prompt.pdf) · [Model representation](figures/model_representation.pdf)

All 66 unordered model pairs occur. Pair support ranges from 346 prompts (kling1.5 with tongyi) to 400 (including CogVideoX with opensora1.2). Among arms actually present, 36 of 25,269 possible edges are absent. Of the 334 prompts with all 12 arms, 312 have all 66 edges, and 311 retain usable overall labels on every edge. Among any observed slate of at least three arms, 370 prompts have complete comparisons and 368 have complete usable overall labels. All 400 observed graphs are connected. [Matchup coverage](figures/model_pair_coverage.pdf)

The following table counts each clip once for FPS, frames and implied duration. Row appearances use raw comparisons. Overall win credit is (wins + ½ ties) / available cross-model consensus judgments involving that generator. It weights edges equally and depends on the opponent mix. Playback duration is frames / FPS and has units of seconds. Across clips, the median is 126 frames, 24 FPS and 5.10 seconds. [Pairwise overall credit matrix](figures/pairwise_preference.pdf)

| Generator | Clips | Row appearances | FPS | Frames | Seconds | Overall denominator | Win credit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CogVideoX | 400 | 4,277 | 8 | 49 | 6.13 | 4,274 | 44.9% |
| easyanimatev4 | 400 | 4,284 | 24 | 144 | 6.00 | 4,284 | 16.8% |
| gen3 | 387 | 4,174 | 24 | 128–256 | 5.33–10.67 | 4,174 | 63.3% |
| kling | 397 | 4,264 | 30 | 153 | 5.10 | 4,263 | 59.3% |
| kling1.5 | 361 | 3,939 | 30 | 153 | 5.10 | 3,939 | 80.9% |
| luma | 395 | 4,248 | 24 | 121–126 | 5.04–5.25 | 4,248 | 40.5% |
| luma1.6 | 392 | 4,218 | 24 | 121 | 5.04 | 4,218 | 49.9% |
| minimax | 400 | 4,281 | 25 | 141 | 5.64 | 4,281 | 77.7% |
| opensora1.2 | 400 | 4,288 | 24 | 102 | 4.25 | 4,286 | 21.3% |
| qingying | 397 | 4,258 | 16 | 96 | 6.00 | 4,258 | 38.8% |
| tongyi | 364 | 3,964 | 30 | 152 | 5.07 | 3,964 | 65.3% |
| vidu | 398 | 4,273 | 16 | 60 | 3.75 | 4,273 | 45.3% |

FPS is constant within each generator in this release. Frame counts and durations also cluster tightly by generator, with gen3 reaching 256 frames and 10.67 seconds. These characteristics can reveal identity or affect perceived motion quality. With one clip per observed cell, generator quality, production settings and favorable generation draws cannot be disentangled. Exclude media characteristics from pre-generation features.

## Judgments, ties and positional effects

The raw distributions below retain original A/B orientation. Tie percentages use all nonmissing labels in that dimension. The raw A share uses decisive rows only. The balanced A share gives equal weight to both presentation orders within each model pair, then equal weight to the 66 pairs. All pairs had decisive observations in both orders. Presentation order may covary with prompt and clip quality. The modest A excess is descriptive evidence, without a causal identification of presentation bias. [Preference distributions](figures/preference_distributions.pdf) · [Tie rates](figures/tie_rates.pdf)

| Target | A | B | Same | Missing | Tie rate | Raw A share | Order-balanced A share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| VQ | 6868 | 6402 | 11964 | 0 | 47.4% | 51.8% | 52.0% |
| MQ | 5327 | 5005 | 14902 | 0 | 59.1% | 51.6% | 51.9% |
| TA | 9447 | 9204 | 6583 | 0 | 26.1% | 50.7% | 50.8% |
| Overall | 10773 | 10224 | 4236 | 1 | 16.8% | 51.3% | 51.1% |

There were **12,668 side swaps** under canonical ordering. Records 466 and 467 refer to the same clip pair. They agree on VQ, MQ and TA and disagree on Overall. Both rows remain in the lineage. Canonical consensus counts that pair once in the first three dimensions and excludes it from overall analysis. The other overall exclusion is a missing value. This leaves 25,231 labeled overall pairs, including 4,235 ties and 20,996 decisive preferences. All other source fields are nonmissing. The audit JSON includes consensus counts, raw record IDs, per-model denominators and all four pairwise matrices. Missing matrix entries have no observations.

Agreement below means the same canonical outcome for both dimensions on the same pair. The first percentage includes ties. The second restricts to pairs where both dimensions selected a side. For example, motion and overall frequently differ by whether either dimension recorded a tie. This is cross-dimension agreement and cannot estimate rater reliability. [Agreement figure](figures/dimension_agreement.pdf)

| Dimensions | Available pairs | Exact agreement | Both decisive | Same winner when decisive |
| --- | ---: | ---: | ---: | ---: |
| MQ × Overall | 25231 | 48.8% | 9917 | 85.6% |
| MQ × TA | 25233 | 31.5% | 7735 | 51.3% |
| TA × Overall | 25231 | 52.6% | 16192 | 71.0% |
| VQ × MQ | 25233 | 59.9% | 7623 | 76.9% |
| VQ × Overall | 25231 | 53.1% | 12337 | 81.8% |
| VQ × TA | 25233 | 36.7% | 10482 | 52.1% |

## Prompt intelligence and grouping

Repeated prompt text accounts for 24,834 row occurrences beyond the first per verbatim string. This largely reflects the matchup design. The 400 unique strings also yield 400 distinct normalized strings. Prompt length is 5–92 Unicode word tokens (median 30, mean 33.705) and 22–564 characters (median 176). A token is a Unicode word run, so multilingual inscriptions and punctuation make token count a rough length measure.

The grouping compares all 79,800 pairs of prompt strings. Add an edge at token-set Jaccard ≥ 0.72, or at Jaccard ≥ 0.25 and ordered-token SequenceMatcher ratio ≥ 0.82. For each prompt the inventory records its highest Jaccard neighbor. Add edges for normalized equality, shared clip paths, and reviewed scene patterns. The patterns identify repeated slot structures or a distinctive repeated scene, such as changing the material of a rolling ball or changing a camera command while the subject walks. Spider-web droplets transforming into galaxies are linked across different wording. Generic camera vocabulary alone does not join prompts. [Grouping rules](../src/framebench/prompts.py) · [Accepted edges and reasons](evidence/group_edges.json)

The edge ledger contains 31 token-Jaccard matches, 3 ordered-token matches and 144 links from 19 reviewed template or motif rules. Edge families can overlap. No distinct prompt strings share a clip path. Transitive closure gives **252 components**. Counts by component size are 230 singletons, 12 pairs, 5 triples, 2 groups of six, and one each of sizes 8, 11 and 100. The largest group uses a repeated stationary-camera, actor/action and background specification. It accounts for one-quarter of the distinct prompts. [Component-size figure](figures/prompt_groups.pdf)

The rule-based tags overlap. For example, 338 prompts mention camera direction, 161 a human-subject cue, 45 an animal cue, 35 a landscape cue, 28 a machine/vehicle cue, 21 a fantasy/science-fiction cue, 14 a sports/performance cue and 11 a text-rendering cue. Fourteen prompts match none of the dictionaries. As a limited motion proxy, 240 prompts match none of the action, speed and sequence cue types, 130 match one, 29 two and one matches all three. This measures wording. An untagged prompt can request complex motion. Neither latent scene difficulty, subject identity nor actual generated motion is annotated by these rules. No embedding weights or API were needed.

## Frozen partition and reproducibility

Seed 1729 shuffles sorted component IDs to break equal-size ties. Assign larger components first, choosing the partition with the smallest incremental squared load across prompt and component counts relative to the 70/15/15 targets. No preference outcomes enter the assignment. Check model and pair coverage afterwards. The 100-prompt component is larger than either nominal holdout, so it remains intact in training. Validation and test have 39 groups each. The holdouts can evaluate generalization to the styles sampled there, with limited precision. [Split manifest](../experiments/rewardbench-v1/split.json) · [Partition coverage](figures/partition_coverage.pdf)

| Partition | Rows | Prompts | Components | Clips | Models | Model pairs | Raw rows per model pair |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| train | 18,163 | 286 | 174 | 3,367 | 12 | 66 | 252–287 |
| validation | 3,677 | 58 | 39 | 681 | 12 | 66 | 50–58 |
| test | 3,394 | 56 | 39 | 643 | 12 | 66 | 44–56 |

All pairwise partition intersections are empty for verbatim prompts, normalized prompts, group IDs, clip IDs and unordered comparison IDs. Grouping is a conservative, text-based proxy for semantic dependence. Undetected paraphrases and overly broad template groups remain possible. The audit is descriptive. Subsequent model selection uses development data alone.

Two complete CPU runs from the verified raw file, with distinct process hash seeds, produced identical SHA-256 values for every one of 18 artifacts, including all nine vector PDFs. Wall times with warm caches were 2.260 and 2.221 seconds on arm64 macOS with Python 3.12.14. These measure the local metadata pipeline, including rendering. [Run record and output digests](evidence/reproduction.json)
