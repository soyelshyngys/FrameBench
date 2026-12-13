# Fixed-generator selection on complete slates

**kling1.5** had the highest mean observed training utility, **0.8216**, over 224 eligible prompts from 135 groups. The next highest training mean was minimax at 0.7603. Training fixed the selection before evaluation. The global ranking, decisive head-to-head and Bradley–Terry rankings, and the three-class expected-credit ranking also selected kling1.5. With a common set of 12 candidates, each of these policies always makes the same choice. [Training scores and fixed choices](evidence/phase3a/fit.json)

A slate is eligible only if every one of its 66 unordered generator matchups has a usable reconciled Overall vote. Give the winning generator one credit, the loser zero and each side of a tie half. Average each generator's credits against its 11 opponents. Every observed edge awards one total credit, so the uniform-generator expected utility is exactly ½ for each complete slate.

## Validation utility

The validation population contains **47 complete prompts from 30 groups**. Each prompt gets equal weight. Intervals resample these 30 groups with replacement 5,000 times. All reported utilities and the gap are paired on the same eligible prompts.

| Selection | Mean utility [95% interval] |
| --- | ---: |
| Uniform random generator, analytical expectation | 0.5000 [0.5000, 0.5000] |
| Fixed kling1.5, chosen by training utility | 0.7969 [0.7413, 0.8485] |
| Retrospective per-prompt maximum observed utility | 0.9613 [0.9477, 0.9745] |
| Retrospective maximum minus fixed selection | 0.1644 [0.1152, 0.2202] |

The observed gap is **16.44 utility points** [11.52, 22.02] on a 0–100 scale. It measures the gap to choosing the best of the recorded clips after observing validation judgments. The experiment cannot determine how much of it prompt text can recover or how the selected generator would perform on another seed. Selection utility is a mean of head-to-head credits and should not be interpreted as the probability of choosing a unique best generator. [Validation utility figure](figures/phase3a/slate_utility.pdf) · [Per-prompt utilities and block intervals](evidence/phase3a/results.json)

Under equal-group validation weighting, the fixed utility is 0.7907 [0.7216, 0.8557] and headroom is 0.1716 [0.1098, 0.2383]. With one utility vector per prompt, the slate-row and equal-prompt views coincide. Partial slates were excluded without imputing missing edges. Binary baseline rankings use probabilities conditional on decisive comparisons. Only the observed win/tie/loss credits enter the utility evaluation. There was no cost or live-generation endpoint.
