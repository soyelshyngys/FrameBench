# Phase 3A development protocol

Frozen before the first fit. The inputs are the Phase 2 development inventory, pinned lineage and frozen split. The export stage verifies the raw file as opaque bytes and reads existing canonical consensus only for development prompt IDs. It writes separate train and validation files containing generator IDs, prompt/group/comparison IDs, Overall consensus and annotation lineage. Every modeling command verifies export fingerprints and membership. Only generator names enter prediction.

The test partition is held out from model fitting and selection. Pooled descriptive outcome summaries were inspected during the initial dataset audit.

## Endpoints and weights

Use one cross-generator observation per prompt and canonical clip pair. The binary population requires decisive reconciled Overall (A or B). The three-class population also includes ties. Missing or contradictory overall labels are ineligible. Within each endpoint, equal-prompt weighting gives each eligible prompt equal mass and divides that mass among its eligible edges. The supporting group view gives equal mass to each eligible group, then to prompts in that group, then to their eligible edges. The row view samples a uniformly random eligible edge. All comparisons between methods use identical observations and weights.

For **this validation milestone**, equal-prompt log loss is the primary probability comparison. Report its lowest-loss learned reference, breaking exact ties in global, head-to-head, Bradley–Terry order. Also identify the validation accuracy comparator under the standing group-macro research protocol and its same tie order. The group-macro accuracy objective and single future test readout in the research plan remain in force. Phase 3A fits on training only. There is no validation tuning, calibration, train-plus-validation refit or model selection on test.

## Fixed model specifications

Fitting weights sum to the original number of eligible training edges within each endpoint. A unit pseudocount thus represents one mean-weight observation. Use the same normalization when refitting the binary head-to-head and Bradley–Terry models with group weights for the prespecified sensitivity. There is no hyperparameter search.

- **Uniform binary.** Probability ½. Use exact expected random accuracy and a fractional confusion matrix (½ in each predicted class per observation). Its F1 is the plug-in F1 of expected counts.
- **Global binary.** Laplace-smoothed decisive win fractions per generator. Convert them to log odds and use the logistic of the strength difference. Different opponent mixes affect these marginal fractions.
- **Head-to-head binary.** Beta(1,1) smoothing on weighted wins/losses for each unordered pair. For known generators with decisive evidence but no decisive mutual edge, use the global binary mapping. Flag this fallback.
- **Bradley–Terry.** Minimize summed weighted logistic negative log likelihood plus half the configured L2 coefficient times the sum of squared abilities. Use centered scores, stable logistic arithmetic, damped Newton steps and the configured gradient convergence check. A disconnected decisive comparison graph is unsupported for a global fit. Separation is regularized.
- **Three-class head-to-head.** Dirichlet(1,1,1) counts on all usable judgments, in canonical win, loss, tie order. A pair observed only in ties is supported here. An unobserved pair is unsupported. All learned predictors reject unknown or identical candidates. The binary models require decisive support for both candidates.

The caller supplies two IDs in any order. Return probabilities in caller order. Choose the highest probability class. Among exactly equal winning candidates choose the lexicographically smaller ID. In three-way prediction prefer the tie class if tied for maximum. Under the existing binary accuracy convention an exact equal score earns ½ credit. Learned-model F1 uses the deterministic class. Never augment the sample with swapped copies.

## Metrics and intervals

Report natural-log loss, binary squared error on P(A), multiclass Brier as the sum of the three squared probability errors, accuracy and macro F1 over the fixed class vocabulary. Zero-denominator class precision, recall or F1 is zero and class supports are shown. Report tie precision/recall/F1, raw and weighted confusion (truth by prediction), pair support and pair metrics. Use ten fixed equal-width reliability bins for P(canonical A | decisive), including 1 in the final bin. Show weighted mean confidence vs weighted observed A share and unweighted counts. Canonical side is a generator-order convention.

Use 5,000 seeded paired validation group resamples per endpoint. Draw the original number of eligible groups with replacement. Retain every member observation of every draw and renormalize its declared weighting over the replicate. Evaluate all methods on the same group multiplicities. Use percentile 95% intervals for metrics and within-replicate differences. For the primary binary analysis report pairwise log-loss and accuracy differences, including each group-fit sensitivity versus its prompt-fit counterpart. These intervals condition on the fitted parameters and grouping and do not adjust for choosing a validation winner.

## Fixed-generator endpoint

Restrict each partition to prompts with exactly one usable Overall edge for every unordered pair of the 12 registered candidates. Each arm receives 1, ½ or 0 against each of 11 opponents. Average credits within prompt, then average utilities equally over eligible training prompts. Choose the fixed arm with highest training mean, breaking ties by exact ID. Freeze this arm for validation. Also choose fixed arms from each learned primary model by mean predicted credit over the 11 opponents: binary conditional win probabilities for binary ranks, win probability plus half tie probability for the three-class rank. Binary ranking scores are conditional on decisive votes.

On complete validation slates, report the selected arm, analytical uniform utility (½ by pair symmetry), hindsight per-prompt maximum, and paired difference of that maximum minus the fixed choice. Use the same group bootstrap and supporting weighting views. The maximum describes a retrospective bound for these single observed clips. Its predictability, expected utility across seeds and provider cost are unknown.

## Provenance

Numerical constants and frozen source fingerprints live in the [configuration](../configs/baselines.toml). Record the exact config, protocol, code, data-export, lock and split hashes before fitting. Record the Git revision and dirty status, package versions, partition counts, fitted parameters, validation predictions, run command and wall time. Use deterministic content hashes for replay. Timing and run receipts are recorded independently of predictions and metrics.
