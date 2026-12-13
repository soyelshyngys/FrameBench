FrameBench found one complete Western cuisine validation case, `prompt_59d637eafecbbf10c8153585`, for the prompt “Close up shot of a table in the restaurant are filled with Western cuisine.” I saved one offline replay, run ID `c3e08bcddb72422ca6cb23b4cd89823c`, retrieved it while sealed, then revealed its recorded judgments.

### Sealed prediction and verified local clips

The experimental lexical policy predicted a **53.46% probability that a judge would prefer `minimax` to `kling1.5`, conditional on choosing a winner**. That gives `minimax` a slight head-to-head edge with ties excluded.

| Policy | Selected generator | Archive member | Verified local clip |
|---|---|---|---|
| Experimental lexical | `minimax` | `videos/minimax/minimax_00136.mp4` | [clip_b5a45e155e11731437b4f88e](http://127.0.0.1:8765/media/clip_b5a45e155e11731437b4f88e?run=c3e08bcddb72422ca6cb23b4cd89823c) |
| Fixed reference | `kling1.5` | `videos/kling1.5/kling1.5_00136.mp4` | [clip_dac64255860a6287011d5657](http://127.0.0.1:8765/media/clip_dac64255860a6287011d5657?run=c3e08bcddb72422ca6cb23b4cd89823c) |

FrameBench marked both MP4s as locally verified and returned a byte size and SHA-256 digest for each. The references identify the archived recordings selected by each policy. Assessing their visual content would require viewing them.

### Revealed historical judgments

The complete 12-generator slate had **66 usable pairwise comparisons**. Each generator faced **11 opponents**, with 1 credit for a win, 0.5 for a tie, and 0 for a loss.

| Generator | Mean preference credit |
|---|---:|
| `minimax` | 0.909091 (10/11) |
| `kling1.5` | 1.000000 (11/11) |

The **lexical-minus-fixed difference was −0.090909**, so `kling1.5` earned one more total credit across the 11 opponents. Its full 11/11 also implies a recorded win against `minimax`. The 53.46% prediction concerns that single decisive matchup. The mean credits summarize each generator’s results across the slate, including ties.

This was one of six curated cached cases. The replay reused existing videos and human annotations and adds no new performance estimate for unseen prompts. Routing v1 missed its primary objective, its secondary selection gain remains uncertain, and the test partition has already been evaluated.
