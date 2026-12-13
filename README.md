# FrameBench

**[Watch the 1 min 47 s demo](docs/demo/framebench-0.2.mp4)** · [Quickstart](#quickstart) · [Technical case study](docs/case_study.md) · [Architecture](docs/architecture.md)

FrameBench tests whether a creative prompt can help choose a video generator that people prefer. Run the local workbench, compare a fixed choice with a text-based recommendation, then reveal the recorded human judgments. The browser, CLI and four MCP tools share one decision history.

Across **three datasets**, the project audited **1,148,689 human preference votes** in two separate contemporary studies (823,169 Rapidata and 325,520 Datapoint AI), alongside 25,234 historical VideoGen-RewardBench comparisons.

**The result** — Among 14 contemporary generator candidates, MiniLM slightly improved pairwise log loss over Bradley–Terry. It changed only three of 45 validation choices and earned lower average utility than always selecting Seedance 2.5. Neither contemporary study advanced to testing.

![Historical replay after revealing the recorded preference credits for kling1.5 and minimax](docs/demo/metadata-reveal.png)

## What you can run

| Capability | Public checkout | Separately authorized installation |
| --- | --- | --- |
| Historical TF-IDF recommendations, 47 validation replays and completed test viewer | Yes | Yes |
| Datapoint AI and Rapidata validation summaries | Yes | Yes |
| Datapoint AI ranking across 14 candidates and 45 validation replays | No | Yes, after provisioning |
| Rapidata inference or live video generation | No | No |

**Contemporary inference requires separately provisioned private frozen artifacts.** The demo includes an [authorized ranking on original text](docs/modern-v2/workbench/recommendation.png). The [public walkthrough](docs/walkthrough.md) works offline after installation, without model downloads, videos or credentials.

**Stack** — Python 3.12, NumPy, SciPy, SQLite, loopback HTTP, HTML/CSS/JavaScript and the official MCP Python SDK. The authorized semantic worker uses CPU PyTorch and Transformers. [Installation modes and access limits](docs/distribution.md)

## Quickstart

From the public repository root, use CPython 3.12.14 and uv 0.9.8. The locked setup was verified locally on macOS arm64.

```sh
uv sync --locked --python 3.12.14 --extra routing --no-dev
.venv/bin/python scripts/workbench.py serve
```

Open [127.0.0.1:8765](http://127.0.0.1:8765). In **Historical routing v1**, search for *Western cuisine*. Select **Predict and save decision**, then **Reveal recorded judgments**. Compare the predicted matchup with the credit each generator earned against all 11 opponents. Reopen the saved decision in **Run history**.

Try **New prompt** for a prediction without a recorded outcome. Use **Study results** to inspect the historical evaluation or the contemporary validation summaries. [Optional historical media](docs/video_pack.md) · [Public verification](docs/distribution.md#public-repository-checks)

## CLI and agents

```sh
.venv/bin/python scripts/workbench.py predict --prompt 'A paper boat turns in a rain puddle.'
uv sync --locked --project integrations/mcp --python 3.12.14
integrations/mcp/.venv/bin/python scripts/check_install.py
```

The last command exercises a fresh public installation over local HTTP and stdio using disposable history. Agents can list cases, create a decision, retrieve it and request a separate reveal. [MCP setup](docs/mcp.md) · [Real Codex calls](docs/modern-v2/workbench/codex-trace.json) · [Recorded reply](docs/modern-v2/workbench/agent-response.md) · [Contemporary commands](docs/modern-v2/workbench/README.md)

## Evidence

| Study and endpoint | Comparison | Paired change in percentage points, 95% interval |
| --- | --- | --- |
| VideoGen-RewardBench, completed test · decisive accuracy, 39 groups | Lexical vs head-to-head, 78.13% vs 77.64% | +0.48 [−0.29, +1.23], missed the +2 target |
| Historical secondary · selection, 40 complete slates | Lexical vs fixed kling1.5 | +2.16 [−1.40, +6.29], uncertain |
| Rapidata validation · alignment, 6 groups | Lexical vs fixed veo31 | +2.05 [−0.31, +6.46], behind matched identity |
| Datapoint AI validation · fulfillment and overall quality, 38 groups | MiniLM vs fixed Seedance 2.5, 56.69% vs 57.00% | −0.31 [−0.87, +0.08] |

Historical probabilities condition on a decisive judgment. Selection credit averages 1 for a win, ½ for a tie and 0 for a loss across 11 opponents. On Datapoint, generator-specific linear scores use either TF-IDF or the frozen Sentence Transformers all-MiniLM-L6-v2 encoder with a training-fitted PCA projection. Pairwise logistic probabilities predict a judge’s vote. The ranking averages forecasts over 13 opponents. Evaluation uses the chosen generator’s recorded vote shares. Semantic log loss was 0.674655 vs 0.675365 for Bradley–Terry, a nominal supporting result. Historical prompt-macro log loss also improved nominally against Bradley–Terry.

Repeated votes share clips. Prompt groups are limited, judges recur and provider versions change. These offline comparisons establish no general routing advantage. There is no live generation, automated video grading, cost estimate or latency measurement.

[Historical test readout](reports/routing_v1_readout.md) · [Contemporary closeout](reports/modern-v2/closeout.md) · [Reproduction and integrity](docs/distribution.md) · [Historical experiments](docs/reproducing.md)

## Generator registries

The following benchmark IDs describe measured versions. FrameBench never resolves them to live endpoints.

- **Historical** — CogVideoX, easyanimatev4, gen3, kling, kling1.5, luma, luma1.6, minimax, opensora1.2, qingying, tongyi, vidu.
- **Datapoint** — flux-3-video, gemini-omni-1.1-flash, grok-imagine-1.5, happyhorse-1.1, kling-3.0-pro, ltx-2.5-pro, minimax-h3-max, pika-2.5, pixverse-v6, ray-3.2, seedance-2.5, veo-3.1, vidu-q3-pro, wan-3.0.
- **Rapidata alignment pilot** — alpha, hunyuan, mochi-1-24-7-25, pika2.2, ray2, sora, sora2-pro, veo3, veo31, wan2.1.

## License

[Apache-2.0](LICENSE) covers original software. See [attribution, upstream terms and exclusions](THIRD_PARTY.md) for KlingAI Research, VideoGen-Eval, Rapidata, Datapoint AI and the pretrained encoder.
