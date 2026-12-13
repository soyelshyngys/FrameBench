# Prompt-conditioned generator selection

**Phase 3B offline validation.** On the 47 complete validation slates, the lexical policy achieved mean observed utility **0.83172**, compared with **0.79691** for the frozen training-selected generator, kling1.5. The paired difference was **+0.03482** (95% group-bootstrap interval **+0.00095 to +0.08613**). The policy switched generators on nine prompts across eight groups. The result concerns the registered secondary endpoint. Primary group-macro pairwise accuracy declined. [Primary results](prompt_conditioned_results.md) · [Slate utility changes](figures/phase3b/slate_changes.pdf)

We saved scores, rankings and argmax selections for all 58 validation prompts before loading validation judgments. Equal scores select the lexicographically first generator. We then joined the saved choices to the exact 47 complete slates in 30 groups used by Phase 3A. Each has one usable Overall edge for each of the 66 unordered generator pairs. Each chosen generator earns its mean credit across 11 opponents, with 1 for a win, 0.5 for a tie and 0 for a loss. The endpoint gives each complete prompt equal weight. Training uses only decisive edges. Binary model probabilities cannot quantify human tie probability or absolute video quality. [Pre-outcome selections and scores](evidence/phase3b/validation_selections.json) · [Frozen Phase 3A selection](fixed_generator_selection.md)

| Selection rule | Generator selections on complete slates | Mean observed utility | Paired-group 95% interval |
| --- | --- | ---: | ---: |
| Lexical score argmax | kling1.5 × 38, minimax × 9 | 0.83172 | [0.78727, 0.88293] |
| Training-selected fixed generator | kling1.5 × 47 | 0.79691 | [0.74126, 0.84848] |
| Matched identity score argmax | kling1.5 × 47 | 0.79691 | [0.74126, 0.84848] |
| Zero-text score argmax | kling1.5 × 47 | 0.79691 | [0.74126, 0.84848] |
| Retrospective observed-slate maximum | Uses judgments from each slate | 0.96132 | [0.94766, 0.97450] |

The lexical-minus-identity estimate and interval equal the lexical-minus-fixed comparison because both controls chose kling1.5 on every slate. The retrospective maximum exceeds the lexical policy by 0.12959 (95% interval 0.08264 to 0.17235). It bounds the observed slate credits using hindsight. It provides no deployable choice or estimate across repeated generation seeds.

## Where selection changed

On all 58 prompts the lexical argmax chose kling1.5 46 times and minimax 12 times. Among the 47 evaluable slates, 9 choices changed (19.15%). Seven switches gained utility, two lost utility and none were neutral. Summed across switched slates, gains contributed +2.00000 and losses −0.36364. The mean gain across all 47 includes the 38 unchanged choices at zero difference.

The three largest and three smallest differences among changed selections are shown below, breaking ties by prompt ID. Every switch chose minimax. One group supplied both the largest gain and a loss. Its combined contribution was +0.68182, or about 42% of the total net gain. These examples describe individual observed slates.

| Prompt | Fixed utility | Lexical utility | Difference |
| --- | ---: | ---: | ---: |
| prompt_352712499929ababf25ee9b5 | 0.22727 | 1.00000 | +0.77273 |
| prompt_bb9de55112fdfc0c3c05d45a | 0.40909 | 0.81818 | +0.40909 |
| prompt_ec66bf4e772040404c4bd22b | 0.54545 | 0.90909 | +0.36364 |
| prompt_8c1975483b2fb8c292aed8a0 | 0.90909 | 0.63636 | −0.27273 |
| prompt_59d637eafecbbf10c8153585 | 1.00000 | 0.90909 | −0.09091 |
| prompt_1b5fbf7e77721322752ad8a3 | 0.63636 | 0.68182 | +0.04545 |

A policy can improve its top choice on a few prompts even when accuracy averaged over every decisive matchup falls. The paired bootstrap resamples 30 complete-slate groups and recomputes the prompt-weighted denominator. Its lower limit for the policy gain is close to zero. Nine changed selections, historical generators and one clip per cell limit generalization. The study measures neither generation cost nor latency. [All changed selections and intervals](evidence/phase3b/results.json)

**Recommended next milestone.** Register one independent readout of the locked comparison, retaining group-macro decisive accuracy as primary and tie-aware complete-slate utility as secondary. Keep the lexical representation and regularization choices fixed. The concentration of the secondary gain in a few switches makes replication more informative than another round of validation tuning.
