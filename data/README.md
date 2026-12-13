# Research inputs

## VideoGen-RewardBench

KlingAI Research released expert comparisons of clips sourced from the third-party VideoGen-Eval collection. The dataset card declares Apache-2.0 and maps the CSV to one upstream split, `eval`. Retain attribution and the release identity when reporting derived results. Recheck the terms of any additional assets before redistributing them. [Pinned dataset card](https://huggingface.co/datasets/KlingTeam/VideoGen-RewardBench/blob/89761f427d55c9b84ec1d0899e250ae85678ceae/README.md) · [Original clip collection](https://github.com/AILab-CVC/VideoGen-Eval) · [Liu et al., Appendix H.1](https://arxiv.org/html/2501.13918v2)

The public CSV is independently downloadable. The separate video archive is listed at 13.4 GB. To retrieve only the metadata from a fresh checkout, run these commands from the repository root after environment setup:

```sh
mkdir -p data/raw
curl --fail --location --output data/raw/videogen-rewardbench.csv.partial \
  https://huggingface.co/datasets/KlingTeam/VideoGen-RewardBench/resolve/89761f427d55c9b84ec1d0899e250ae85678ceae/videogen-rewardbench.csv
uv run --locked python scripts/verify_metadata.py data/raw/videogen-rewardbench.csv.partial && \
  mv data/raw/videogen-rewardbench.csv.partial data/raw/videogen-rewardbench.csv
```

The reference checksum lives in [the research configuration](../configs/research.toml). The verified file is 8,127,072 bytes with 25,234 rows, 400 distinct verbatim prompt strings and 12 model IDs. Appendix H.1 describes 420 prompts and about 26.5k pairs. FrameBench uses the released bytes as its sampling frame. The paper also describes a separate, larger preference-training collection. [Release file listing](https://huggingface.co/datasets/KlingTeam/VideoGen-RewardBench/tree/89761f427d55c9b84ec1d0899e250ae85678ceae) · [Source paper](https://arxiv.org/abs/2501.13918)

Each row has a shared prompt, two model IDs, two clip paths, per-side FPS and frame count, and four human judgments. The field definitions and paper identify `TA` as **text alignment**. The other targets are visual quality (`VQ`), motion quality (`MQ`) and overall preference (`Overall`). Observed raw overall counts are 10,773 `A`, 10,224 `B`, 4,236 `same`, and one empty value. One unordered clip pair occurs twice with conflicting overall judgments. These are input properties measured before cleaning. [Field definitions](https://huggingface.co/datasets/KlingTeam/VideoGen-RewardBench#data-fields)

## Related resources checked on 2026-12-11

| Resource | What is available | Relevance and reuse boundary |
| --- | --- | --- |
| VidRouteBench | The authors' v0.2 preview documents prompt and score tables, a frozen evaluator and an encrypted test split. The public arm CSV includes sampling configurations and per-clip cost estimates. The preview excludes raw generated clips. | A later budget experiment could use its human-calibrated proxy quality and costs computed from A800 time at the authors' assumed hourly rate. Keep this a separate study. The repository lists Apache-2.0 and identifies upstream prompt, model and preference sources with their own terms. Its RewardBench-derived human control overlaps our source. [Paper](https://arxiv.org/abs/2611.28099) · [Preview and licensing notes](https://github.com/dayuwang401/VidRouteBench#data) · [Public arm table](https://raw.githubusercontent.com/dayuwang401/VidRouteBench/main/data/gen/arms.csv) |
| VBench | The authors publish evaluator code and prompt suites and link a separate collection of sampled videos. The original suite evaluates 16 dimensions. | Useful for a later study of how automatic metrics agree with held-out human judgments. Asset and checkpoint terms need review per component. The repository's code license is Apache-2.0. [Official repository](https://github.com/Vchitect/VBench) · [Code license](https://github.com/Vchitect/VBench/blob/master/LICENSE) |

Only the RewardBench CSV is an initialization input. Raw files and local derivatives under `data/` are ignored by Git.
