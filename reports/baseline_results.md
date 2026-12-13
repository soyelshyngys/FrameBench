# Generator-identity baselines on validation

Bradley–Terry achieved the lowest prompt-weighted decisive log loss (0.456665). Head-to-head achieved the highest prompt-weighted accuracy (78.73%) and group-weighted accuracy (77.84%). Their paired log-loss difference was 0.000171 for head-to-head minus Bradley–Terry, with a 95% interval of [−0.002765, 0.002123]. Retain both references. Head-to-head is the accuracy comparator under the standing research plan. These are development results from one frozen validation partition.

## Inputs and reconciliation

| Population | Train | Validation |
| --- | ---: | ---: |
| Raw annotation rows | 18,163 | 3,677 |
| Unique canonical comparisons | 18,162 | 3,677 |
| Extra duplicate annotations | 1 | 0 |
| Raw missing Overall / unresolved Overall conflicts | 1 / 1 | 0 / 0 |
| Raw ties / usable consensus ties | 3,089 / 3,088 | 600 / 600 |
| Usable decisive comparisons | 15,072 | 3,077 |
| Eligible binary prompts / groups | 286 / 174 | 58 / 39 |
| Usable three-class comparisons | 18,160 | 3,677 |
| Eligible three-class prompts / groups | 286 / 174 | 58 / 39 |
| Complete usable slates / eligible groups | 224 / 135 | 47 / 30 |

**Why 20,996 decisive comparisons?** Phase 2 counted 25,234 raw rows. Subtracting 4,236 raw ties and one missing label leaves 20,997 decisive annotations. The two annotations for records 466 and 467 concern the same CogVideoX–opensora1.2 clip pair. One says tie and one favors B. Consensus marks that pair's Overall as unresolved. Its B annotation therefore contributes no decisive comparison, giving 20,996. The same operation removes one raw tie from the usable tie count. Reconciliation retains the original row IDs and preserves agreement on the other dimensions. The pair and the separate missing label both occur in training. Release-wide figures here come from the original audit. [Phase 2 evidence](evidence/audit.json)

The existing development export contained aggregate statistics and prompt membership. The preparation command verified the raw byte hash and Phase 2 ledger hashes, then used the development prompt allowlist before decoding row labels. Each export record joins back to the original annotation IDs. The fit and evaluation commands separately verify the pinned development-file hashes and each record's frozen group and partition. [Input and code fingerprints](evidence/phase3a/prefit.json) · [Preregistered protocol](../docs/phase3a_protocol.md)

The test partition is held out from model fitting and selection. Pooled descriptive outcome summaries were inspected during the initial dataset audit.

## Decisive Overall preferences

Population: 3,077 validation comparisons, 58 eligible prompts and 39 groups. The table gives each prompt equal mass. Brackets are 95% percentile intervals from 5,000 paired draws of whole validation groups. Loss uses natural logarithms. Brier is squared error on P(canonical A wins | decisive). For the fair coin, F1 uses expected confusion counts. All learned parameters come from training.

| Model | Log loss | Brier | Accuracy, % | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| Uniform | 0.6931 [0.6931, 0.6931] | 0.2500 [0.2500, 0.2500] | 50.00 [50.00, 50.00] | 0.4999 [0.4989, 0.5000] |
| Global win rate | 0.4573 [0.4267, 0.4904] | 0.1492 [0.1375, 0.1617] | 78.43 [76.24, 80.35] | 0.7843 [0.7621, 0.8035] |
| Head-to-head | 0.4568 [0.4257, 0.4901] | 0.1489 [0.1371, 0.1614] | 78.73 [76.42, 80.68] | 0.7873 [0.7641, 0.8067] |
| Bradley–Terry | 0.4567 [0.4250, 0.4912] | 0.1490 [0.1371, 0.1618] | 78.43 [76.24, 80.35] | 0.7843 [0.7621, 0.8035] |

Global win rate and Bradley–Terry produced the same binary decisions here, with different probabilities. Head-to-head models each matchup directly. Its paired accuracy advantage over Bradley–Terry was 0.30 percentage points [−0.11, 0.63]. This sample leaves the ordering of those two methods uncertain. The primary Bradley–Terry fit converged in six Newton iterations with gradient infinity norm below 1e−12. [Fitted parameters](evidence/phase3a/fit.json)

| Primary fit | Group-macro log loss | Group-macro accuracy, % | Row log loss | Row accuracy, % |
| --- | ---: | ---: | ---: | ---: |
| Uniform | 0.6931 | 50.00 | 0.6931 | 50.00 |
| Global win rate | 0.4673 | 77.65 | 0.4624 | 78.00 |
| Head-to-head | 0.4666 | 77.84 | 0.4624 | 78.39 |
| Bradley–Terry | 0.4673 | 77.65 | 0.4617 | 78.00 |

Evaluating by group gives large and small prompt families equal influence. Row weighting gives more weight to prompts with more eligible edges. For conditional per-pair breakdowns, renormalize the original endpoint weights within each matchup. All 66 validation pairs are covered, with 21–56 decisive comparisons each. For head-to-head, luma versus qingying had 42.53% conditional accuracy on 43 edges, while easyanimatev4 versus kling1.5 had 100% on 53. These small cells illustrate heterogeneity and are unsuitable for choosing new features. The results file includes support, class counts and all four metrics for every matchup. [Pair metrics and bootstrap contrasts](evidence/phase3a/results.json) · [Validation reliability and bin counts](figures/phase3a/binary_reliability.pdf)

## Training-weight sensitivity

Both fits use the same eligible training comparisons and total likelihood weight. Under equal-prompt fitting, the 100-prompt family has 100/286 of training mass (34.97%). Under equal-group fitting it has 1/174 (0.57%). The table uses **prompt-weighted validation** for both fits. Differences are group fit minus prompt fit with paired group intervals.

| Method | Group-fit log loss | Loss change [95% interval] | Group-fit accuracy, % | Accuracy change, pp [95% interval] |
| --- | ---: | ---: | ---: | ---: |
| Head-to-head | 0.459638 | +0.002802 [−0.003664, +0.009576] | 77.60 | −1.13 [−1.73, −0.40] |
| Bradley–Terry | 0.458232 | +0.001567 [−0.004294, +0.007846] | 77.60 | −0.84 [−1.30, −0.35] |

Changing the fitting weights altered some binary decisions and reduced validation accuracy in both prespecified sensitivities. This contrast changes the weights of all families and cannot isolate a causal effect of the largest one.

## Wins, losses and ties

Population: 3,677 usable validation comparisons, 58 prompts and 39 groups, including 600 ties. The Dirichlet-smoothed head-to-head model assigns a probability to each class. Brier is the **sum** of three squared class-probability errors. All values below use equal prompt weight.

| Metric | Estimate [95% interval] |
| --- | ---: |
| Multiclass log loss | 0.7970 [0.7592, 0.8526] |
| Multiclass Brier | 0.4652 [0.4397, 0.5023] |
| Accuracy | 0.6589 [0.6139, 0.6898] |
| Macro F1 | 0.5157 [0.4862, 0.5374] |
| Tie precision | 0.6614 [0.5174, 0.7714] |
| Tie recall | 0.0633 [0.0458, 0.0794] |
| Tie F1 | 0.1156 [0.0845, 0.1432] |

| Human judgment ↓ / prediction → | A win | B win | Tie |
| --- | ---: | ---: | ---: |
| A win | 1,196 | 298 | 10 |
| B win | 350 | 1,212 | 11 |
| Tie | 296 | 267 | 37 |

The raw confusion matrix contains only 58 tie predictions. Of 600 observed ties, 37 were correctly classified. Pair identity can estimate the frequency of ties, but the maximum-probability rule rarely identifies the particular tied clip comparison. Group-weighted accuracy was 62.94% and row-weighted accuracy 66.49%. Alphabetical canonical A/B frequency depends on the ordering convention. [Weighted and raw confusion](figures/phase3a/three_class_confusion.pdf)

## Reproduction and interpretation

The [CLI](../scripts/baselines.py) exposes prepare, account, fit, predict, evaluate and run. Two CPU replays with different Python hash seeds reproduced the fit, all 3,677 validation prediction records, metrics, paired bootstrap results and three figures byte for byte. The scientific artifacts exclude runtime and Git status. Those fields belong to the separate receipt. [Validation predictions](evidence/phase3a/validation_predictions.jsonl.gz) · [Replay hashes and times](evidence/phase3a/reproduction.json) · [Run receipt](evidence/phase3a/run_receipt.json)

Intervals quantify validation sampling uncertainty conditional on the fitted methods. They omit uncertainty from training, missed semantic grouping, and generation seeds. Generator versions are historical, each observed prompt–generator cell has one clip, and no measured generation costs or latency are available. RewardBench was introduced for post-generation video reward evaluation. This adaptation predicts before observing pixels, so published video-evaluator accuracies answer a different question. Prompt-conditioned improvement has yet to be tested.

The next experiment should compare a regularized prompt-by-generator interaction model against head-to-head on group-macro accuracy and Bradley–Terry on prompt-weighted log loss. Fit its text vocabulary and weights on training groups, include an identity-only ablation, and use the same validation observations and paired uncertainty protocol. Reserve test for the separately planned final readout.
