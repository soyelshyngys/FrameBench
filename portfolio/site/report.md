# How much of the oracle gap can a router use?

**FrameBench · Phase 7A · Development analysis · 14 December 2026**

**Decision — defer further adaptive routing experiments.** On previously inspected validation prompts, the semantic policy made too few useful changes for a veto rule to deliver a meaningful improvement. More expressive predictors would have to identify new opportunities. The current data gives little evidence that these opportunities are predictable from text across independent creative briefs.

## What was measured

FrameBench studies selection **before generation**. Datapoint AI collected blind human choices combining prompt fulfillment and overall quality. The original 14-generator cohort has 218 complete training prompts in 186 families and 45 validation prompts in 38 families. Each prompt has one clip per generator, 91 unordered matchups and ten binary choices per matchup. That yields 198,380 training votes and 40,950 validation votes. The 239,330 votes cover just 224 development families.

Observed utility is a generator's mean vote share against the other 13 opponents. Average prompts within family, then families equally. A 5–5 split contributes half credit. The comparator, Seedance 2.5, was selected on training. All intervals below are paired whole-family bootstrap percentiles from 5,000 draws with seed 62026, conditional on the frozen decisions, clips and observed judge pool. They omit model selection, training variability and dependence from reused judges. No new held-out evaluation took place.

## The cost of choosing with hindsight

Fixed Seedance scored 57.00% on validation. After seeing all votes, choosing each prompt's best observed clip scored 70.73%. This maximum uses information unavailable to a prompt router.

| Validation comparison | Advantage, percentage points | 95% interval |
|---|---:|---:|
| Choose and score with all ten votes | +13.73 | +10.98 to +16.80 |
| Choose and score with the same five votes | +15.13 | +12.49 to +18.14 |
| Choose with five, score with the other five | +9.61 | +6.72 to +12.77 |
| Same-panel minus disjoint-panel gain | +5.53 | +4.77 to +6.26 |

For every one of the 4,095 validation matchups, randomly allocate five of ten recorded votes without replacement using the observed side counts. Choose the generator with the highest aggregate wins, breaking ties by ascending raw ID. Compare to Seedance on the scoring half, swap roles and average 512 allocations per prompt before grouping. The panels agreed on the winner 37.29% of the time under these weights.

The +5.53 points use unrounded paired differences. This measures optimism from reusing a **five-vote** panel. It does not estimate a correction for the ten-vote maximum. The panels contain disjoint votes and may share judges. They always share the same clips. Neither the repeat-generation advantage nor the fraction predictable from prompt text can be identified here.

## Why a more complex policy is premature

Only one of eight category leaders repeated from training to validation, Gemini Omni 1.1 Flash on stylized animation. This comparison uses weighted category means with each prompt initially contributing inverse family size. Validation support ranged from two to six families per category. Picking the maximum among 14 generators within each small subset amplifies noise. This observation generates a replication question.

MiniLM reduced group-weighted log loss from 0.675365 for Bradley–Terry to 0.674655 across the 40,950 validation choices. Better probability estimates need not change which generator ranks first.

TF-IDF always selected the fixed generator on validation. MiniLM achieved 56.69%, a paired change of −0.309 points [−0.871, +0.081]. It changed three of 45 decisions, improving one and worsening two. Even with perfect hindsight, a veto limited to choosing between MiniLM and Seedance gains at most **+0.0405 points** here. Compute the positive part of each prompt's observed gain, then average within and across groups. The bound applies only to these proposals. Forcing more switches by weakening regularization performed worse in the existing grouped training comparison.

## Precision and next evidence

For a one-point true gain, an illustrative paired group SD of ten points and independent groups, the normal approximation needs 785 fresh groups for 80% probability that a two-sided 95% interval excludes zero in the positive direction. The planning formula is ceil(((1.959964 + 0.841622) × SD / gain)²) with both in the same units. At five and fifteen points SD this gives 197 and 1,766 groups. This sensitivity calculation cannot guarantee success on a practical threshold or rare switches.

Keep Phase 7B deferred pending diverse, independent contemporary human comparisons, version-matched generators, independent generation draws and panel controls. Preserve both contemporary reserves. The earlier historical study's registered primary objective remains unmet.

## Credit and reproducibility

Derived by FrameBench from [Datapoint AI, Text-to-Video Human Preferences 326K](https://huggingface.co/datasets/datapointai/text-to-video-human-preferences-326k/tree/49295b5d625c04480c92c33a2b4c502bf571110b), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include cohort restriction, canonical orientation, grouping, aggregate utility, conditional vote resampling and uncertainty analysis. No endorsement implied. No ballots, gated prompts, rater identifiers, contemporary fits or footage are included.

The aggregate [snapshot](evidence.v1.json) contains denominators, source digests, intervals and planning scenarios. The [source notes](sources.txt) describe the release boundary. Verification against the full input data requires separate authorization.
