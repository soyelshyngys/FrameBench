# VidRouteBench as an economic-routing benchmark

**Recommendation:** pursue a separate, CPU-only economic-routing study after the RewardBench preference experiment. The public preview supports replay from scored clips and arm costs. It changes the outcome, arm space and cost basis, so it cannot directly validate a RewardBench-trained human preference score. [Wang, VidRouteBench v2](https://arxiv.org/html/2611.28099v2)

## Availability and schema

Inspected the authors' public Git tree at `3af5508e2f71890d357b750bfa5fff8253aff223`. The tree lists `data/gen/prompts.csv` (177,311 bytes), `arms.csv` (2,174 bytes), `labels.csv` (7,393,797 bytes), a compressed multi-seed score table, and encrypted test material. A bounded public read returned the score CSV header. Only the small prompt inventory was read in full for the overlap audit. The generated videos are excluded from the preview and the replay computation uses the tables. [Release tree](https://github.com/dayuwang401/VidRouteBench/tree/3af5508e2f71890d357b750bfa5fff8253aff223) · [Score file listing](https://api.github.com/repos/dayuwang401/VidRouteBench/contents/data/gen/labels.csv?ref=3af5508e2f71890d357b750bfa5fff8253aff223)

| Table | Available keys and measurements |
| --- | --- |
| Prompt inventory | `prompt_id, split, text, source, dims, group` |
| Arm registry | `arm, family, config, usd_per_clip, heldout`. Config contains resolution, frame count, inference steps and guidance scale. |
| Per-clip outcomes | `prompt_id, arm, seed, target` plus 12 component columns covering VideoReward outputs, alignment, motion, consistency, sharpness, contrast and colorfulness. The target is a frozen, human-calibrated proxy. |
| Independent-seed panel | The release documents repeated draws with per-clip proxy scores. These enable a within-arm variability study within the panel's support. |
| Test material | An encrypted test file and digest are listed. Accessible train/dev metadata is the basis of this assessment. |

## Generator and cost coverage

The accessible 16-arm registry contains seven named family IDs. The configuration summary below is read from the public CSV. The paper discusses a sealed HunyuanVideo 1.5 family separately. It does not appear among the 16 accessible arm rows. [Pinned arm registry](https://raw.githubusercontent.com/dayuwang401/VidRouteBench/3af5508e2f71890d357b750bfa5fff8253aff223/data/gen/arms.csv)

| Generator ID | Steps available | Resolution (height × width) | Frames |
| --- | --- | --- | ---: |
| cogvideox5b | 15, 25, 50 | 480 × 720 | 49 |
| cogvideox2b | 25, 50 | 480 × 720 | 49 |
| wan21_13b | 12, 25, 50 | 480 × 832 | 81 |
| wan22_5b | 10, 20, 40 | 480 × 832 | 121 |
| wan22_a14b | 40 | 480 × 832 | 81 |
| ltx097d | 4, 8 | 512 × 640, plus 384 × 512 at 8 steps | 97 |
| kandinsky5 | 50 | 512 × 768 | 121 |

The authors convert measured A800 GPU-seconds to estimated infrastructure expense using **USD 1.50 per GPU-hour**. The registry contains USD 0.00246 to 0.2975 per clip. Those values describe a historical hardware and pricing assumption. Vendor API charges, present-day end-to-end latency, and costs of RewardBench arms remain unknown. A future study should sweep the assumed price and compare quality at each budget against the best prompt-independent feasible arm mixture. [Cost configuration](https://github.com/dayuwang401/VidRouteBench/blob/3af5508e2f71890d357b750bfa5fff8253aff223/configs/cost.json) · [Authors' data notes](https://github.com/dayuwang401/VidRouteBench#data)

## External validity and reuse

The downloaded prompt inventory contains **1,625 rows, 1,624 normalized strings and 260 upstream group IDs**, with 1,220 train and 405 dev rows. Sources are VBench (755), VBench-2 (809) and TA-Hard (61). Comparing input text only against the 400 RewardBench prompts found zero normalized matches and zero matches under the frozen Jaccard/ordered-token thresholds. This is evidence of additional text coverage. Different expressions of the same semantic task can escape the check. The human-control portion derives from RewardBench, and the proxy target was calibrated using human preferences. Independence of supervision is therefore unproven. [Measured overlap](evidence/vidroutebench_prompts.json) · [Reproducible check](../scripts/inspect_vidroutebench.py)

Keep the two studies' arms, split definitions, utility targets and denominators distinct. A valid external question is whether a **routing method**, refit on the second benchmark with its own labels, improves proxy quality at matched compute expense on held-out semantic groups. A pooled human-preference leaderboard or a direct price transfer would confound outcome definition with model and hardware changes.

The repository declares Apache-2.0. Its authors identify VBench, VBench-2 and TA-Hard prompt sources, several separately licensed model checkpoints, and the RewardBench-derived human control. Review the terms of the specific assets before adoption or redistribution. Full score-table integrity, generation reproduction and decrypted test access were outside this metadata inspection. [Repository license](https://github.com/dayuwang401/VidRouteBench/blob/3af5508e2f71890d357b750bfa5fff8253aff223/LICENSE) · [Release documentation](https://github.com/dayuwang401/VidRouteBench#data)
