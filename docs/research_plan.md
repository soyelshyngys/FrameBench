# Research plan

## Question and estimand

Given a previously unseen creative prompt and two **known** candidate generators, can prompt-conditioned scores choose the output preferred by a human more often than prompt-independent methods? At decision time we know the prompt and candidate IDs. At evaluation time we look up the human judgment on the recorded clips. The primary estimand is paired improvement in overall preference accuracy on decisive, observed comparisons, averaged across held-out prompt groups.

The starting material is a public reward-model evaluation split repurposed for this routing study. Frozen internal partitions measure generalization within this release. Comparisons sharing a prompt or clip are dependent. Only 400 distinct prompt strings underlie the 25,234 rows, and the number of independent semantic groups may be smaller. [Release inventory, provenance and limitations](../data/README.md)

## Hypotheses and decision rule

- **H1, primary.** Prompt-by-generator interactions improve held-out overall accuracy over the strongest development-selected prompt-independent comparator. The null is a gain of zero or less.
- **H2, diagnostic.** Removing the text interactions reduces held-out performance when all other fitting choices are fixed. Compare the router with its intercept-only generator ranking. Report the effect descriptively.
- **Budget hypothesis, deferred.** At matched expected cost, a router improves expected quality over the best feasible prompt-independent mixture of arms. This requires costs and outcomes for the same arms, configurations and population. RewardBench supplies no generation cost or latency. [VidRouteBench protocol](https://arxiv.org/html/2611.28099v2)

Proposed success criterion, fixed before fitting: a gain of at least **2 percentage points** on the primary metric, with the lower bound of a paired 95% interval above zero. Two points is an engineering target chosen for this study. Report the estimate and interval even if the criterion fails. An interval spanning zero leaves the directional claim unresolved.

## Cohort and leakage controls

1. Verify the pinned digest. Audit schema, side orientation, label vocabulary, missingness by dimension, duplicate and reversed clip pairs, and coverage per prompt and candidate pair. Canonicalize unordered pairs and flip A/B outcomes together. Count an identical comparison once. Exclude conflicting judgments for a repeated pair on the affected dimension and report how many were removed.
2. Group equal Unicode-normalized, whitespace-normalized, case-folded prompt strings. Review high-similarity near duplicates using prompt text alone. Link paraphrases, template variants and rows sharing clip IDs into connected groups before splitting. Persist the grouping rule, audit decisions and group IDs. Keep labels out of grouping decisions.
3. Use the frozen Phase 2 train/validation/test manifest, built with seed 1729 and 70/15/15 group-based targets. It has 174 training, 39 validation and 39 test components. Large template groups stay intact. This supersedes the provisional 20% test and five-fold development proposal. The verifier asserts zero overlap of raw and normalized prompts, groups, clip IDs and comparison IDs. [Assignment and checksum](../experiments/rewardbench-v1/split.json)
4. Check candidate support in each partition and document out-of-support comparisons. Use only known candidate IDs in the primary cohort and report eligibility and excluded counts. Preserve the locked split through model selection. Fit all learned preprocessing, vocabulary, priors, regularization and calibration on training data alone during model selection.
5. Allowlist prompt text and candidate IDs for prediction. Withhold paths, row order, source IDs, FPS, frame counts, videos, all four human labels and derived win statistics from the held-out prompts. Check side-swap symmetry and an ablation with the same data and fitting budget.

## Model comparisons

| Method | Fitting and prediction |
| --- | --- |
| Uniform choice | Exact expected credit of a fair coin, 0.5 on each decisive pair. This is a sanity check. |
| Global win rate | Rank candidates by Laplace-smoothed wins among decisive training comparisons. Ignore prompt text. |
| Head-to-head prior | Estimate a smoothed decisive win probability for each unordered candidate pair. Use the global ranking for unseen pairs. Captures persistent matchups that a single ranking can miss. |
| Bradley–Terry | Fit regularized generator strengths to decisive training comparisons. Predict from their score difference. This adjusts for differences in opponent strength. |
| Prompt-conditioned challenger | Fit a regularized pairwise logistic model with generator intercepts and generator-specific sparse TF-IDF weights. Subtract the two candidate scores. A text term shared by both candidates would cancel in this difference. |

Fit the three learned prompt-independent baselines on training groups. Select the comparator and hyperparameters by primary accuracy on the frozen validation partition, breaking exact comparator ties in table order. Freeze the final choices, refit them on train plus validation, and report all baselines on the same eligible test cohort in one planned readout. Label test-driven revisions exploratory.

## Metrics and uncertainty

- Primary: restrict `Overall` to `A` or `B` after cohort construction. Score a correct choice as 1, an incorrect choice as 0 and exactly equal predicted scores as 0.5. Average over comparisons within each normalized prompt, then over prompts within each group, then equally over groups with decisive labels. Publish counts at every level.
- Ties and missing values: report raw and eligible coverage for every dimension. For a secondary decision-utility measure, include `same` with 0.5 credit for either choice and exclude missing judgments. Treat `VQ`, `MQ` and `TA` as separate exploratory endpoints. Report per-pair support and micro-accuracy alongside the primary macro result.
- Uncertainty: compute router-minus-baseline differences on the same held-out groups. Resample whole groups with replacement 10,000 times using the recorded seed, carrying both predictions and all rows together. Use the 2.5th and 97.5th percentiles of the mean differences. Report effective group count, interval in percentage points and the distribution of group-level effects. This interval conditions on the fitted models and observed groups. Report the validation result separately and describe the large training-only template.

## Threats to validity

The comparison graph can have missing edges, repeated clips, order effects and uneven opponent strength. Check pair coverage and results under side reversal. Short benchmark prompts and historical model versions limit transfer to production traffic and new generators. A judgment compares particular clips, so generator skill, generation settings and sample luck are entangled. One aggregate preference field cannot establish annotator agreement. Excluding human ties changes the target population, especially for motion. Report that change alongside the tie-inclusive sensitivity result.

Small effective sample size may yield wide intervals even with many pair rows. Sparse text features can miss semantic differences or memorize near duplicates. Group and feature audits precede evaluation. A hindsight best arm or a score on a different benchmark cannot establish an improvement on this endpoint.

## Boundary of the result

A successful study supports choosing between two known candidates on similar prompts under recorded comparisons. It cannot establish the value of a full-slate policy when outcomes are missing, the benefit of another generation attempt, or the performance of an online service. Those questions need additional observations, an explicit simulator or instrumented live runs with new evaluation designs.
