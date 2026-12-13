# Prompt-conditioned preference prediction

**Phase 3B offline validation.** Adding lexical features produced 77.25% group-macro accuracy on decisive Overall preferences. The saved head-to-head predictor reached 77.84%. The paired difference was −0.59 percentage points (95% interval −1.41 to +0.21). This misses the registered two-point improvement target. A separate complete-slate endpoint favored the lexical policy. Evidence for a general routing advantage is **inconclusive**. [Registered comparison contract](../docs/phase3b_protocol.md) · [Generator selection results](prompt_conditioned_selection.md)

## Population and fitting

The frozen exports supplied 15,072 decisive training edges from 286 prompts in 174 groups and 3,077 decisive validation edges from 58 prompts in 39 groups. The fitting likelihood gives each training prompt equal total mass and divides it among its decisive edges. We scale those weights to sum to the number of fit edges. The primary evaluation first averages within prompt, then within group, then across groups. Prompt-macro and row-micro scores answer different questions. Equal predicted scores receive half accuracy credit. All five predictors have identical validation coverage.

The lexical model fits an identity effect and a generator-specific word TF-IDF effect. A pair's logit is the difference between its two generator scores. An orthonormal generator contrast makes the parameters identifiable. We fit vocabulary and IDF to unique fold-training prompts and fit an identity-only ablation using the same decisive edges, weights, folds and optimizer. The model sees prompt text and known generator identities. [Model implementation](../src/framebench/lexical.py) · [Experiment configuration](../configs/phase3b.toml)

### Training-only grouped cross-validation

Every training comparison received a held-out probability at each candidate setting. Selection uses pooled group-macro accuracy, then group-macro log loss, then stronger regularization. The lexical model selected λ = 16. All four identity fits tied on accuracy and λ = 4 minimized their group-macro log loss. The two selected fits reached 76.87% and 76.65% OOF accuracy respectively. These scores were used for configuration selection. [OOF predictions](evidence/phase3b/oof_predictions.jsonl.gz) · [Fold membership](../experiments/phase3b/folds.json)

| Ridge λ | Lexical accuracy | Lexical log loss | Identity accuracy | Identity log loss |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 75.471% | 0.50714 | 76.646% | 0.48557 |
| 4 | 76.306% | 0.48397 | 76.646% | 0.48541 |
| 16 | 76.874% | 0.48140 | 76.646% | 0.48550 |
| 64 | 76.849% | 0.48811 | 76.646% | 0.49081 |

| Fold | Training edges / prompts / groups | Held-out edges / prompts / groups | Vocabulary | Held-out OOV occurrences | Held-out nonzero density |
| ---: | --- | --- | ---: | ---: | ---: |
| 0 | 7,832 / 150 / 139 | 7,240 / 136 / 35 | 954 | 59.61% | 2.09% |
| 1 | 13,015 / 247 / 139 | 2,057 / 39 / 35 | 1,000 | 59.20% | 2.07% |
| 2 | 13,078 / 248 / 139 | 1,994 / 38 / 35 | 1,000 | 58.02% | 2.03% |
| 3 | 13,152 / 249 / 139 | 1,920 / 37 / 35 | 1,000 | 57.10% | 2.08% |
| 4 | 13,211 / 250 / 140 | 1,861 / 36 / 34 | 1,000 | 57.45% | 1.97% |

Both sides of each fold cover all 12 generators and 66 matchups. Fold 0 held out the intact 100-prompt family. The pooled metric gives each eligible group equal influence. All 40 fold fits converged. The largest fold gradient infinity norm was below 1.0 × 10⁻⁸. The full-training lexical and identity fits took 44 and 12 iterations respectively. [Fold diagnostics and support](evidence/phase3b/cv.json) · [Full-training parameters and feature coverage](evidence/phase3b/fit.json.gz)

## Validation performance

Intervals use 5,000 paired whole-group bootstrap draws. They describe sampling uncertainty on the observed validation groups conditional on the fitted models. Independent recomputation from the saved Phase 3A predictions recovered the reference scores and intervals within 10⁻¹².

| Predictor | Group accuracy (95% interval) | Group log loss | Group Brier | Prompt accuracy | Prompt log loss | Prompt Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lexical | 77.25% [74.68, 79.90] | 0.46803 | 0.15310 | 78.16% | 0.45579 | 0.14833 |
| Matched identity | 77.65% [75.16, 80.23] | 0.46729 | 0.15290 | 78.43% | 0.45683 | 0.14906 |
| Head-to-head | 77.84% [75.32, 80.52] | 0.46664 | 0.15262 | 78.73% | 0.45684 | 0.14891 |
| Bradley–Terry | 77.65% [75.16, 80.23] | 0.46733 | 0.15291 | 78.43% | 0.45667 | 0.14904 |
| Lexical with zero text | 77.84% [75.26, 80.44] | 0.46933 | 0.15332 | 78.45% | 0.46106 | 0.15004 |

| Registered paired contrast, lexical minus reference | Estimate | 95% interval |
| --- | ---: | ---: |
| Group accuracy vs. head-to-head | −0.59 pp | [−1.41, +0.21] pp |
| Group accuracy vs. identity ablation | −0.40 pp | [−1.11, +0.28] pp |
| Prompt log loss vs. Bradley–Terry | −0.00088 | [−0.00706, +0.00648] |

The lexical model's prompt-weighted probability scores improved slightly while its primary accuracy declined. The prompt log-loss interval spans differences in both directions. Binary Brier is the mean squared error of the candidate-A probability. Each probability conditions on a decisive judgment. Phase 3A's three-class head-to-head remains the reference for human ties. [Paired interval figure](figures/phase3b/decisive_accuracy.pdf) · [All estimates, paired differences and intervals](evidence/phase3b/results.json) · [Three-class reference](baseline_results.md)

| Predictor | Row-micro accuracy | Row-micro log loss | Row-micro Brier |
| --- | ---: | ---: | ---: |
| Lexical | 77.80% | 0.46117 | 0.15050 |
| Matched identity | 78.00% | 0.46187 | 0.15112 |
| Head-to-head | 78.39% | 0.46239 | 0.15107 |
| Bradley–Terry | 78.00% | 0.46169 | 0.15110 |
| Lexical with zero text | 77.93% | 0.46629 | 0.15217 |

## Registered diagnostics

Zeroing the text vector uses the jointly estimated generator intercepts. Lexical features changed 74 of 3,077 pair decisions relative to that control. Compared with the independently fitted identity model they changed 66 decisions, and compared with head-to-head they changed 88. Across all 58 validation prompts the lexical model produced 22 distinct complete rankings. On 51 prompts its ordering differed from zero-text inference. All 66 generator pairs had decisive support, ranging from 21 to 56 prompts and 18 to 38 groups per pair. Machine-readable pair metrics condition the primary group-balanced mass on each matchup. [Per-pair and per-group metrics](evidence/phase3b/results.json) · [Validation predictions](evidence/phase3b/validation_predictions.jsonl.gz)

Relative to head-to-head, accuracy rose in 11 groups, fell in 18 and was unchanged in 10. The three largest gains accounted for 42% of the sum of positive group differences. Relative to the ablation, the corresponding counts were 12, 13 and 14. The six registered extremes versus head-to-head each contain one prompt. Their IDs trace directly to the frozen ledger.

| Validation group | Decisive edges | Lexical accuracy | Head-to-head accuracy | Difference |
| --- | ---: | ---: | ---: | ---: |
| group_ef29bc80c4b1f6bb1580278b | 46 | 69.57% | 65.22% | +4.35 pp |
| group_df43ea1b8c7fbe6a656a3232 | 29 | 72.41% | 68.97% | +3.45 pp |
| group_45a93b492c37bfbc2a7d8d2d | 59 | 79.66% | 76.27% | +3.39 pp |
| group_da94ecf38290882d381eba9d | 46 | 65.22% | 71.74% | −6.52 pp |
| group_9173b71e8a2321c8c15ec84a | 51 | 70.59% | 76.47% | −5.88 pp |
| group_702b21ecbbb655d80f22141a | 61 | 77.05% | 81.97% | −4.92 pp |

The full-training vocabulary contained 1,000 terms. Nonzero density was 3.12% in training and 2.10% in validation. On validation, 60.78% of unigram and bigram occurrences fell outside the retained vocabulary, including terms removed by pruning. All 58 validation prompts retained features, ranging from 4 to 49 distinct terms. No internal holdout produced an empty vector. The synthetic controls verify signed effects, swap symmetry, identity-only fitting and the empty-vector fallback.

## Reproducibility and limits

The protocol and five-fold assignment were committed at `1b2f32c` before fitting. Two complete CPU runs with different Python hash seeds reproduced eight substantive artifacts byte for byte, including both PDFs, all 15,072 OOF rows, all 3,077 decisive validation rows, model parameters and bootstrap results. A second implementation recomputed OOF and validation group accuracies and lexical slate utility from the saved rows with absolute tolerance 10⁻¹². End-to-end wall times including figures were 10.97 s and 2.17 s on macOS arm64. The first run built the plotting font cache. The training stages took 1.91 s and 1.81 s. The new dependency is SciPy 1.18.1 for sparse matrices, identifiable contrasts, stable logistic probabilities and L-BFGS-B. [Hashes, environment, commands and timings](evidence/phase3b/reproduction.json)

The test partition is held out from model fitting and selection. Pooled descriptive outcome summaries were inspected during the initial dataset audit. Phase 3B decoded text only for authorized development prompt IDs and produced zero test predictions or scores. This historical reward-evaluation dataset contributes one observed clip per prompt–generator cell. The intervals omit training variability, uncertainty about semantic grouping and variation across generation seeds. Adaptation to newer generators, absolute video quality, acceptance and regeneration decisions would require separate evidence. Generation costs and latency are unmeasured.
