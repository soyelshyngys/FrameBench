# FrameBench · portfolio drafts

## GitHub description

Local video-model recommendation research with frozen preference models, grouped evaluation, replayable human judgments and a four-tool MCP workbench.

## Technical summary

I built FrameBench to test whether a creative prompt improves generator selection over a strong fixed policy. I adapted three human preference datasets, grouped related prompts to limit leakage, compared identity baselines with lexical and semantic models, and froze decisions before scoring them. The Python workbench exposes the same saved run through the CLI, browser and local MCP server. It makes the evaluation inspectable even when the challenger loses.

## CV

- Built a CPU preference pipeline across three separately evaluated benchmarks using Bradley–Terry, TF-IDF and frozen MiniLM representations, training-only preprocessing and paired prompt-group bootstrap intervals.
- Integrated offline recommendation and replay across HTTP, CLI and four MCP tools with SQLite persistence, verifying 16,380 archived validation probabilities within 10⁻¹² and all 150 research fingerprints.

## LinkedIn project description

Would a model that better predicts people’s votes also pick better video generators? I built FrameBench to measure both. On 45 Datapoint AI validation prompts, a semantic preference model using a pretrained MiniLM encoder slightly lowered log loss against Bradley–Terry. It switched away from the fixed choice three times and lost utility overall. I kept the two contemporary test partitions closed. The local workbench lets a reviewer save a recommendation, inspect the forecast and separately reveal recorded judgments. The public package includes historical replay and contemporary results. Contemporary inference needs separately authorized artifacts.

## Interview preparation

| Likely question | Evidence to explain |
| --- | --- |
| Why one decision service? | Separate clients can save and reopen the same SQLite run. A reveal needs a persisted ID. Human outcomes cannot enter a prediction response. |
| What did you train? | Generator intercepts and text interactions. A sigmoid of score differences enforces reversal symmetry. Training-only PCA reduces 384 dimensions to 16. Sentence Transformers provided the frozen encoder. |
| Which comparison matters? | The historical primary comparator was head-to-head on decisive accuracy. The contemporary selection comparator was the best training-fixed arm. Include independent identity controls. |
| Why group by prompt? | Multiple edges reuse clips, and several prompts can share a template. Paired group resampling preserves those dependencies. It cannot eliminate cross-group judge reuse. |
| Why can a better forecaster lose? | Log loss scores every edge. Utility depends on the top choice. Of three semantic switches on Datapoint, only one helped. |
| Why stop? | Neither contemporary challenger passed its development criteria. The historical +0.48-point gain missed a +2-point target. Avoid turning development selection into a confirmatory claim. |
| What remains unknown? | Transfer to new versions, independent generation seeds, provider cost and latency. The authorized mode also depends on privately held fits. |

Credit KlingAI Research’s VideoGen-RewardBench, VideoGen-Eval, Rapidata, Datapoint AI and Sentence Transformers’ pretrained all-MiniLM-L6-v2. FrameBench trained preference models only. [Terms](../THIRD_PARTY.md) · [Case study](case_study.md) · [Demo](demo/README.md)
