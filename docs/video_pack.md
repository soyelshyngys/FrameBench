# Historical validation clips

The local workbench can play the actual VideoGen-RewardBench clips selected by the two frozen policies. Each recording belongs to one historical prompt–generator cell. A switch has two recordings and a shared selection has one. The human judgment reveal uses the archived complete-slate credit against all 11 opponents. Watching the two selected clips does not recompute that credit.

## Acquire once and replay offline

From the repository root with the existing routing environment installed, run the following commands. Acquisition alone needs the official dataset host. A complete, already verified cache lets the same command finish locally.

```sh
.venv/bin/python scripts/video_pack.py acquire
.venv/bin/python scripts/video_pack.py verify
.venv/bin/python scripts/workbench.py serve
```

Open [the workbench on loopback](http://127.0.0.1:8765). After acquisition the same walkthrough works with internet access disabled.

1. In **Benchmark replay**, enable **Clips available**. The default complete-slate view shows **6 of 47 cases**. Clearing the filter restores the library. **Include incomplete slates** makes all 58 validation cases available for browsing.
2. Pick a prompt and click **Predict and save decision**. Play the selected clips, seek with the native controls, and expand **Clip provenance** for the member, checksum and dataset revision.
3. Click **Reveal recorded judgments**. A favorable switch means that the experimental selection received more recorded credit than the fixed selection on that slate. A shared selection refers to the same recording.
4. Open **Run history** to return to the saved decision, including after an application restart. Uncached prompts continue in metadata-only mode.

## Which clips were selected

Before retrieving media, the planner joined the archived Phase 3B validation ranking to the Phase 3A complete-slate observations. It classified changed generator choices by the sign of lexical credit minus fixed credit and kept shared choices separately. Within each category it sorted by stable prompt ID and took the first two. An equal-credit switch is outside these three categories. The selected paths come from the checksum-verified canonical clip ledger. Rerun `.venv/bin/python scripts/video_pack.py plan` to reproduce the selection when the local Phase 2 lineage is present. Acquisition and offline replay can use the committed manifests directly. [Selection with canonical IDs](../experiments/video-pack-v1/selection.json)

| Illustrative prompt | Member number | Fixed recording | Experimental recording | Revealed outcome |
| --- | --- | --- | --- | --- |
| Spider weaving a web | 00361 | kling1.5 | minimax | Favorable switch |
| Table of Chinese cuisine | 00137 | kling1.5 | minimax | Favorable switch |
| Table of Western cuisine | 00136 | kling1.5 | minimax | Unfavorable switch |
| Making sushi in the forest | 00216 | kling1.5 | minimax | Unfavorable switch |
| Slapstick cartoon | 00463 | kling1.5 | Same recording | Unchanged |
| Girl walking with a dog | 00132 | kling1.5 | Same recording | Unchanged |

An original member is named `videos/<generator>/<generator>_<number>.mp4`. The browser passes the full original prompt to frozen inference. The shorter names in this table identify examples. The pack deliberately includes gains, losses and shared choices. It cannot estimate how frequently any of these occurs.

## Source and verification

KlingTeam released VideoGen-RewardBench with a declared Apache-2.0 license. The pack uses revision `89761f427d55c9b84ec1d0899e250ae85678ceae`. The receipt records the stable official source URL, publisher LFS SHA-256 and archive length. Selective reads verify individual members. The full-archive digest is publisher metadata and remains locally unverified. [Pinned release](https://huggingface.co/datasets/KlingTeam/VideoGen-RewardBench/tree/89761f427d55c9b84ec1d0899e250ae85678ceae) · [Original clip receipt](../experiments/video-pack-v1/originals.json)

The downloader requires a four-byte ZIP signature probe, HTTP 206, exact byte intervals and archive length, and identity encoding. It closes a response with inconsistent headers before reading its body. Python's ZIP64 reader accesses the directory, selected local headers and selected compressed payloads. Before extraction it checks the member sizes and limits the pack to 12 originals, 250 MiB of cumulative archive response bodies and 500 MiB of local media. If all six cases cannot fit, the planner maximizes category coverage, then case count, with prompt IDs breaking ties. All six fit this acquisition.

| Verified acquisition | Measurement |
| --- | ---: |
| Publisher archive length | 13,419,145,962 bytes |
| Archive directory entries | 4,704 |
| Compressed payloads of ten selected members | 91,274,621 bytes |
| All archive response bodies, including probe, headers and directory | 91,781,312 bytes (87.53 MiB), 197 ranges |
| Original MP4s on disk | 91,277,184 bytes (87.05 MiB) |
| Playback derivatives | 0 |

The archive transfer meter excludes the separate publisher tree metadata response and HTTP transport headers. Each original played directly as H.264. The six kling1.5 recordings are 1920 × 1080 and the four minimax recordings are 1280 × 720.

Range reservations and consumed bytes persist in the ignored transfer journal across retries. A per-cache lock serializes acquisitions. The extractor checks the canonical ID and member path, declared size and CRC-32, hashes the streamed original, and atomically installs the verified file. A conflicting cached copy fails verification. The offline verifier rereads each file and checks its size, CRC-32, SHA-256 and canonical mapping. The metadata-only handoff includes the acquisition and playback receipts. Local playback captures belong under the ignored runs directory. The MP4s, transfer journal, temporary files and user run database stay local.

The 63 files in the workbench research fingerprint inventory matched before and after Phase 4B. The aggregate SHA-256 was `aa3a52a12ca3f361a0412e7822bd971627400842230d9c434e1f7f6ffde5ee22` on both checks. The existing workbench regression also reproduced all 47 complete validation rankings and the archived switch probabilities to its registered tolerance of 1e−12. [Research fingerprint inventory](workbench/verification.json)

## Reproduce the browser checks

With the verified pack installed, run the browser check from the repository root. This destination keeps new screenshots and the receipt under the ignored local runs directory.

```sh
FRAMEBENCH_PLAYBACK_OUTPUT="$PWD/experiments/runs/playback-review" node scripts/check_video_playback.mjs
```

The harness uses installed Chrome on macOS. Set `FRAMEBENCH_CHROME` to the Chrome executable on another installation. It launches a temporary loopback server with isolated SQLite history, blocks outgoing server connections and external page requests, and exercises the actual workbench controls. It records decoded dimensions, duration, frame count, playback advance, seek position and local HTTP range status for each original. It also checks the uncached state, original decision identity after reveal, and run recovery after restart. A 390-pixel viewport exercises mobile layout in desktop Chrome. [Playback receipt](workbench/videos/playback.json) · [Metadata-only demonstration](walkthrough.md) · [Clip terms](../THIRD_PARTY.md)
