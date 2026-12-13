# A metadata-only routing decision in one minute

This narrated, captioned demo follows one real Western cuisine validation run in the local workbench. Chrome captured five screen views with an empty clip cache and an isolated run database. Each view is held for twelve seconds. [Watch the demo](demo/metadata-replay.mp4) · [Launch instructions](../README.md#quickstart)

| Time | What happens |
| --- | --- |
| 00:00 | Select the Western cuisine prompt from the 47 complete validation slates. Its 12 candidates are historical generators. |
| 00:12 | **Predict and save decision** commits both choices. The fixed policy chooses kling1.5. The experimental policy chooses minimax, with a 53.46% probability of beating kling1.5 given a decisive matchup. The human judgments are sealed and the selected clips show their metadata-only state. |
| 00:24 | **Reveal recorded judgments** opens the historical assessment. Across 11 opponents each, kling1.5 earns 1.0000 credit and minimax earns 0.9091. Win = 1, tie = 0.5, loss = 0. This illustrative switch lost 0.0909 credit. |
| 00:36 | **Run history** reopens that same saved decision. The recorded credits summarize human comparisons of the original benchmark outputs. |
| 00:48 | **Study results** shows the completed held-out evaluation. The accuracy gain over head-to-head was +0.48 percentage points (95% interval −0.29 to +1.23), below the registered +2-point target. The secondary selection gain was uncertain. Lower log loss against Bradley–Terry was a nominal supporting result. The fixed generator remains the default. |

![Both selected generators and their recorded slate credits, displayed as text in the workbench](demo/metadata-reveal.png)

To reproduce the sequence, launch a fresh source checkout with the reviewer quickstart, leave the optional clip pack uninstalled and select **Western cuisine**. The browser demonstration uses recorded metadata from KlingTeam’s VideoGen-RewardBench. The separate, previously recorded Codex transcript documents how a client made the corresponding tool calls. [Benchmark attribution](../THIRD_PARTY.md) · [Recorded MCP trace](mcp/codex-trace.json) · [Completed study](../reports/routing_v1_readout.md)
