# Routing feasibility

**Proceed to Phase 3 for pairwise prediction between known generators on unseen prompt groups.** The metadata supplies a usable label and the pre-generation inputs for this question. Phase 2 contains descriptive evidence about coverage. A predictive advantage over prompt-independent baselines remains an open question.

| Task | What can be evaluated | Conditions and limits |
| --- | --- | --- |
| A · Pairwise human preference | Compare a router's choice with a recorded, decisive overall vote for two known generators on a new prompt group. | 20,996 unique eligible overall comparisons. Fit on train, select on validation and perform one locked test readout. Include human ties in a secondary analysis and publish coverage. |
| B · Rank multiple candidates | Evaluate agreement of a predicted ordering with observed edges, or rank by a predefined score on complete slates. | All 400 observed-model graphs are connected and have at least three nodes. 370 are complete over their available models, or 368 when every edge must have usable overall consensus. Ties, cycles and an estimator's transitivity assumptions affect any total order. |
| C · Choose one generator before generation | On a complete slate, score the chosen generator's recorded clip against every other available clip, giving ties half credit. Compare policies on the same prompts and slates. | 311 prompts support all 12 arms with usable overall labels. Define the opponent distribution and handling of equal scores in advance. This is a historical one-draw utility. Regeneration value, an absolute best arm and live expected quality across seeds are unidentified. Report selection into the complete subset. |
| D · Judge a generated video after generation | The preference field could validate an evaluator comparing two actual clips from the same prompt. | Phase 2 has no pixels or audio. The CSV alone cannot assess the quality of a new video or establish an absolute accept/reject threshold. That study needs licensed media access and independent evaluator validation. |

## Strength and limits of the evidence

Of 26,400 possible prompt–matchup cells for 400 prompts and the entire registry, 25,233 are observed (95.58%). Restricting to arms present for each prompt gives 25,233 of 25,269 potential edges (99.86%). Much of the gap is generator absence on particular prompts. Ignoring that distinction would penalize an unobserved generator. The reason for absence is unknown, so a complete-case routing claim applies to its measured cohort.

A single recorded clip supplies all its incident judgments. Comparing these judgments as independent draws would understate uncertainty. The descriptive tie-adjusted overall win rates also span a wide range across generators. The fixed-ranking and head-to-head comparators therefore belong in the primary experiment. A high pairwise score by itself can reflect generator identity.

Use the **prompt-family connected component** as the resampling and partition unit. Within a normalized prompt, average over eligible observed edges. Within a component, average over prompts. Then weight components equally. For the final paired comparison, bootstrap the held-out components as blocks, carrying both methods' predictions together. Report the number of groups with eligible observations and an interval conditional on this split and the fitted methods. Thirty-nine test components set the scale of independent evidence. A two-point improvement may be difficult to resolve. Run-to-run generation variance and inter-rater agreement cannot be estimated here.

The largest template contains 100 prompts and stays entirely in training. The test population omits that specific template. A raw prompt-weighted training metric would give it substantial influence. Document this design effect and report group-macro and micro metrics. The other groups are operational leakage controls. Their statistical independence and semantic completeness are assumptions.

The benchmark does not contain current traffic, new model versions or unseen generator families. Its 12 historical model IDs, one clip per observed model–prompt cell, fixed model-specific FPS and sparse missing edges limit extrapolation. The four judgments are correlated aspects of a shared comparison. They cannot serve as independent replication. No cost-quality or generation-latency conclusion follows.

## Phase 3 boundary

Use the frozen train/validation assignment for the planned prompt-independent baselines. Keep the test group IDs sealed for model selection. Exclude the one conflicted and one missing overall pair, preserve tie-inclusive sensitivity, and retain the same evaluation cohort for every method. The go decision is limited to establishing those baselines. [Research protocol](../docs/research_plan.md) · [Measured audit](dataset_audit.md)
