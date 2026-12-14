# FrameBench

**[Explore FrameBench](https://soyelshyngys.github.io/FrameBench/)** · [Try a historical prompt](https://soyelshyngys.github.io/FrameBench/#playground) · [Watch the walkthrough](portfolio/media/framebench-0.3.mp4) · [Transcript](portfolio/media/transcript.md) · [Research report](portfolio/site/report.md)

**FrameBench is an open-source framework for learning from human preferences and testing how to choose a video generator.**

Can reading a creative brief help pick a video generator people prefer? FrameBench compares text-based rankings with a strong fixed choice. MiniLM improved the forecast of individual votes slightly over Bradley–Terry on Datapoint AI validation. It did not improve generator selection over the fixed choice.

We audited **1,148,689 human votes** across two separate contemporary datasets (823,169 Rapidata and 325,520 Datapoint AI), plus **25,234 historical comparisons** from VideoGen-RewardBench. The evaluation cohorts cover 10, 14 and 12 generator versions respectively. Each study uses its own prompts, criteria and opponents. Votes on the same clips do not count as new prompts or independent generations.

[Interactive benchmarks](https://soyelshyngys.github.io/FrameBench/#benchmarks) · [Phase 7A report](portfolio/site/report.md) · [Technical case study](docs/case_study.md) · [Architecture](docs/architecture.md) · [Quickstart](#quickstart)

![FrameBench overview with a recorded forecast for an original canoe scene](portfolio/media/overview.jpg)

## What did the prompt add?

On 45 Datapoint AI validation prompts in 38 groups, training-selected Seedance 2.5 earned **57.00%** mean preference share. TF-IDF chose it every time. MiniLM changed three decisions and scored **56.69%**. The paired difference was −0.309 percentage points, with a 95% group interval of −0.871 to +0.081. The historical study also missed its registered primary objective. Neither contemporary study advanced to reserved evaluation.

Phase 7A investigated why a much higher hindsight score did not translate into useful routing. Splitting the recorded votes revealed how much an observed winner can benefit from being chosen and scored by the same panel. **Adaptive experiments are paused** pending independent contemporary preference data with repeated generations.

![The advantage from choosing in hindsight shrinks when different votes score the winner](portfolio/media/research.jpg)

## Inspect the evidence

The [interactive site](https://soyelshyngys.github.io/FrameBench/) separates historical, Rapidata and Datapoint results. Filter the generator rankings, inspect how training and validation differ, or follow the split-panel experiment. The canoe example replays a public MiniLM forecast on an original prompt. In the Playground, the released historical word model runs entirely in the browser. Rank the Chinese cuisine and Western cuisine examples, then reveal their judgments. One switch helped and the other hurt. A custom prompt has no recorded result. The static site keeps decisions in the browser tab.

The separate Python workbench uses NumPy and SciPy for scoring. Its command line, loopback HTTP service and four Model Context Protocol (MCP) tools share a decision history in SQLite. Each run saves its ranking before a separate operation can reveal a historical judgment. The public distribution excludes contemporary weights, gated annotations and original footage.

From the repository root, serve only the site folder and open [localhost](http://127.0.0.1:8877/).

```sh
python3 -m http.server 8877 --bind 127.0.0.1 --directory portfolio/site
```

Run the browser model tests with `node --test portfolio/historical.test.mjs` using Node 24. The static site needs no build step. Its [mobile view](portfolio/media/mobile.jpg) and [sources](portfolio/site/sources.txt) are included. The v0.3.0 website accompanies the unchanged v0.2.0 Python runtime.

See the [site data credits](portfolio/site/sources.txt) and [verification scope](docs/distribution.md#interactive-site-and-release-verification).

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
