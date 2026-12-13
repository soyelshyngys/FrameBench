# Routing version 1 · Final reserved-test readout

**The lexical router missed the registered primary objective.** Across 39 reserved prompt groups, decisive accuracy was 78.13% for lexical and 77.64% for the saved head-to-head reference. The paired difference was **+0.48 percentage points** (95% interval **−0.29 to +1.23**). The point estimate fell short of +2 points, the lower bound fell below zero, and even the upper bound fell below +2 points. The direction of a smaller effect remains uncertain. [Registered protocol and success rule](../docs/phase3c_protocol.md) · [Test contrasts](figures/phase3c/test_contrasts.pdf)

**The secondary selection gain persisted in direction.** On 40 complete slates, the lexical policy gained **+0.02159** mean observed credit over fixed kling1.5 (nominal 95% interval **−0.01399 to +0.06294**). This interval admits a loss and a gain. Omitting any single eligible group preserved the positive estimate. The test result provides insufficient precision to establish a general selection advantage. The earlier validation result remains a separate development observation. [Phase 3B validation selection](prompt_conditioned_selection.md)

## Frozen input and endpoint coverage

The prediction freeze contains all 56 test prompt IDs from 39 groups, all 12 candidate generators, their complete rankings and 3,696 matchup probabilities for each of five predictors. Generator scores and argmax policies were committed before test judgments were opened. Of the 3,696 possible prompt–pair cells, 3,394 had observed canonical judgments and 302 were unobserved. The ledger contains 1,325 canonical A wins, 1,522 B wins and 547 human ties. There were zero duplicate annotations, unresolved Overall conflicts or missing Overall labels among the observed test comparisons. [Label-free predictions and selections](evidence/phase3c/test_predictions.json.gz) · [Prediction freeze](evidence/phase3c/prediction_freeze.json)

| Endpoint | Comparisons | Prompts | Groups | Contribution |
| --- | ---: | ---: | ---: | --- |
| Decisive Overall | 2,847 observed wins/losses | 56 | 39 | Equal edges within prompt, equal prompts within group, equal groups |
| Complete-slate observed utility | 2,640 usable edges | 40 | 31 | Equal prompts, 66 edges per slate, ties earn half credit |

The 547 ties remain available for complete-slate evaluation. Sixteen prompts lacked all 66 usable overall edges. Their frozen predictions remain available. [Canonical observation lineage](evidence/phase3c/observed_edges.jsonl.gz) · [Detailed endpoint results](evidence/phase3c/results.json)

## Decisive pairwise preferences

All predictors scored the same observed edges. Binary log loss uses natural logarithms; Brier is squared error on the probability of a canonical A win conditional on a decisive judgment. An exactly balanced probability earns half accuracy credit. The table gives aggregated test estimates. The machine-readable results include the paired 95% interval for each metric difference and the interval for each individual estimate.

| Predictor | Group accuracy (95% interval) | Group log loss | Group Brier | Prompt accuracy | Prompt log loss | Prompt Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lexical | 78.13% [75.22, 80.95] | 0.46104 | 0.14991 | 76.16% | 0.49238 | 0.16166 |
| Head-to-head | 77.64% [74.78, 80.35] | 0.46970 | 0.15328 | 75.78% | 0.50268 | 0.16510 |
| Matched identity | 77.70% [74.66, 80.50] | 0.46799 | 0.15284 | 75.83% | 0.49916 | 0.16435 |
| Bradley–Terry | 77.70% [74.66, 80.50] | 0.46797 | 0.15284 | 75.83% | 0.49958 | 0.16443 |
| Lexical with zero text | 78.41% [75.49, 81.14] | 0.47025 | 0.15327 | 76.32% | 0.49755 | 0.16390 |

The paired lexical-minus-identity accuracy difference was **+0.43 pp** (−0.28 to +1.13). Against zero-text inference it was **−0.28 pp** (−0.96 to +0.40). The supporting prompt-weighted log-loss comparison favored lexical over Bradley–Terry by **−0.00720** (nominal 95% interval −0.01388 to −0.00048). That finding concerns probabilistic forecasts. A more accurate probability estimate can leave the selected candidate unchanged. The protocols specify no family-wise multiplicity adjustment. [All matched contrasts](evidence/phase3c/results.json)

| Predictor | Row-micro accuracy | Row-micro log loss | Row-micro Brier |
| --- | ---: | ---: | ---: |
| Lexical | 76.64% | 0.48690 | 0.15965 |
| Head-to-head | 76.33% | 0.49523 | 0.16252 |
| Matched identity | 76.36% | 0.49233 | 0.16181 |
| Bradley–Terry | 76.36% | 0.49264 | 0.16187 |
| Lexical with zero text | 76.85% | 0.49177 | 0.16163 |

## Generator selection and influence

The lexical policy chose kling1.5 39 times and minimax 17 times across all 56 test prompts before eligibility was known. Evaluation includes the 40 complete slates. A generator's utility is its mean credit across its 11 opponents. The retrospective maximum uses each prompt's observed judgments and describes a hindsight bound.

| Policy | Choices on eligible slates | Mean utility | Nominal 95% interval |
| --- | --- | ---: | ---: |
| Lexical argmax | 27 kling1.5, 13 minimax | 0.78750 | [0.72500, 0.84298] |
| Training-selected fixed | 40 kling1.5 | 0.76591 | [0.70388, 0.81818] |
| Matched identity argmax | 40 kling1.5 | 0.76591 | [0.70388, 0.81818] |
| Zero-text argmax | 40 kling1.5 | 0.76591 | [0.70388, 0.81818] |
| Retrospective observed maximum | Best observed generator per slate | 0.96023 | [0.94346, 0.97658] |

The lexical policy switched on **13 of 40 prompts (32.5%)** across **10 groups**. Eight switches gained credit, five lost credit, and none were neutral. Across changed prompts the gains summed to +1.77273 and losses to −0.90909. Within-group netting yielded seven positive groups (+1.50000 total), three negative groups (−0.63636 total), and 21 neutral groups. The largest positive contributor accounted for 24.24% of all positive net group credit. Two groups tied for the largest negative contribution, each accounting for 35.71% of negative net group credit.

Removing each of the 31 eligible groups in turn gave lexical-minus-fixed means from **+0.01282 to +0.02948**. No single omission reversed the sign. The bootstrap interval can still cross zero because it varies the multiplicity of many groups simultaneously. The reported secondary estimate retains every eligible group. [Test influence figure](figures/phase3c/test_influence.pdf) · [All omissions and switches](evidence/phase3c/results.json)

## Verification and scope

The clean Phase 3B implementation at `1b806cb` reproduced all eight substantive archives exactly, including the fits and paired bootstrap results. The final readout used the original archived fits. Protocol commit `3d1d83c` preserved the two-point target, specified 5,000 whole-group bootstrap draws with seed 1729, and registered inference without refitting. The validation check at `3981781` reproduced all 3,077 decisive prediction records, rankings on 58 prompts, and pairwise and slate estimates and intervals. Commit `1a599ad` sealed the label-free test grid. [Clean-source receipt](evidence/phase3c/clean_phase3b_replay.json) · [Frozen inputs and source hashes](evidence/phase3c/inputs.json) · [Validation agreement](evidence/phase3c/validation_check.json)

Independent calculations using saved predictions and canonical edges recovered the primary group-macro accuracy, paired differences against both main references, secondary utility difference, bootstrap intervals, and all leave-one-group-out estimates within 10⁻¹². An unchanged replay reproduced the prediction freeze, scored edges, result, independent verification and both PDFs byte for byte. Initial local scoring including figures took 0.61 s and replay scoring took 0.57 s on macOS arm64. These are analysis runtimes. Additional expenditure was $0. The experiment used the existing locked dependencies. [Commands, runtimes and replay digests](evidence/phase3c/reproduction.json)

The test partition was excluded from model fitting, feature learning, hyperparameter selection, and model scoring until this readout. Earlier pooled descriptive dataset summaries included its outcomes. This partition has now been evaluated for routing version 1. Later methods developed in response to this evidence require fresh data for an untouched final evaluation.

This benchmark supports offline comparisons of historical, named generators on recorded clips from the same release. Each prompt–generator cell has one observed clip. The 39 groups may retain semantic dependencies. The intervals condition on the fitted parameters and group construction and omit repeated-generation variability. The data provide no generation cost, generation latency, absolute quality threshold, or validated accept/retry policy.

**Offline demonstration.** Show fixed kling1.5 as the reference policy alongside the frozen lexical choice for the same prompt. Reveal the observed credits only after showing both decisions, including switches that lost credit. For an incomplete slate, show the saved choice and mark complete-slate utility unavailable. Present the two held-out endpoints separately and label the demonstration as historical replay.
