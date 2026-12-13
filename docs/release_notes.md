# FrameBench 0.1.0 · local portfolio release candidate

Version 0.1.0 brings together the completed historical routing study, a CPU-first replay workbench and a four-tool local MCP adapter. The reviewer entry point is the full source checkout or the unpacked source archive. The wheel contains the Python package and browser assets. The workbench launch script resolves the frozen research assets relative to the source root. [Reviewer quickstart](../README.md#quickstart) · [Case study](case_study.md) · [Portfolio description and CV drafts](portfolio.md)

## Contents and acquisition

| Workflow | Included in source | Obtained or created locally |
| --- | --- | --- |
| CPU inference | `src/framebench/lexical.py`, the workbench core, `reports/evidence/phase3a/fit.json`, `reports/evidence/phase3b/fit.json.gz` (coefficients, vocabulary, IDF), `reports/evidence/phase3c/inputs.json`, both project metadata and root lock | Private tool environment and locked NumPy/SciPy environment |
| Browser, saved decisions and metadata-only replay | `scripts/workbench.py`, packaged HTML/CSS/JS, `experiments/workbench-v1/{cases,manifest}.json`, frozen split, validation judgments in `reports/evidence/phase3a/results.json` | SQLite decision/reveal store under `experiments/runs/workbench/`, created on first use |
| Completed study | `configs/phase3c.toml`, `reports/evidence/phase3c/{results.json,test_predictions.json.gz}`, protocols, original frozen prediction provenance and final readout | No additional download |
| Raw metadata and audit | Pinned revision and SHA-256 in `configs/research.toml`, dataset CLI, audit and provenance receipts | Optional 8,127,072-byte CSV under `data/raw/` and regenerated lineage/development files under `data/processed/` |
| Original clip playback | `scripts/video_pack.py`, range reader, six-case selection and original-member receipts in `experiments/video-pack-v1/` | Ten verified original MP4s and transfer journal under `data/cache/`. The bounded acquisition works directly from the committed manifests. |
| MCP client | `scripts/mcp_server.py`, `scripts/codex_mcp_config.py`, adapter, optional project and lock in `integrations/mcp/`, documented tool schemas and genuine trace | Separate SDK environment. An actual Codex session uses the reviewer's own client and login. SDK discovery runs locally. |
| Portfolio review | Technical case study, Mermaid architecture, reviewer instructions, metadata-only screenshots and a one-minute captioned replay | Raw capture frames, audio stems and private history stay in local working storage |

The metadata-only source archive is assembled from the reviewed working files with a `framebench-0.1.0/` prefix. It includes the code license and third-party terms. Earlier commits contain playback imagery and machine-derived author metadata. Source scripts, tests, configuration examples and both lockfiles travel with the frozen artifacts. Research commands that reference earlier registration commits require a Git checkout with its history. The SQLite database, local configuration, environments, raw CSV, downloaded media, signed delivery URLs and temporary recordings are outside the source handoff. [Inventory and integrity manifest](../experiments/workbench-v1/manifest.json) · [Reproduction guide](reproducing.md)

## Interpretation and attribution

The registered accuracy gain against head-to-head missed its target. The test selection gain over fixed kling1.5 was positive with an interval spanning zero. The log-loss improvement against Bradley–Terry is nominal supporting evidence. The release therefore presents a fixed default and an experimental lexical policy. Preference credit comes from historical human comparisons on complete slates. The six curated replay cases illustrate application behavior. [Held-out readout](../reports/routing_v1_readout.md)

KlingAI Research released the benchmark annotations, and the underlying historical clips came from VideoGen-Eval. The pinned dataset card declares Apache-2.0. The numerical implementation uses NumPy and SciPy. The local adapter uses the official MCP Python SDK. Codex supplied the reasoning and tool selection in the archived demonstration. [Pinned dataset card](https://huggingface.co/datasets/KlingTeam/VideoGen-RewardBench/blob/89761f427d55c9b84ec1d0899e250ae85678ceae/README.md) · [VideoReward paper](https://arxiv.org/abs/2501.13918) · [VideoGen-Eval](https://github.com/AILab-CVC/VideoGen-Eval) · [NumPy](https://numpy.org/) · [SciPy](https://scipy.org/) · [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/)

## License and public identity

The maintainer selected Apache-2.0 for FrameBench’s original code. The public demo and its poster use only the workbench interface and historical metadata. The public Git author name and email are still for the maintainer to choose. [Code license](../LICENSE) · [Benchmark and media terms](../THIRD_PARTY.md)

[Release verification record](release_verification.md) · [Recorded walkthrough](walkthrough.md) · [Roadmap](roadmap.md)
