# FrameBench · Research walkthrough

Silent browser capture with embedded captions. The historical cases illustrate different outcomes. All contemporary results are recorded.

- 00:00.0 — Can a prompt help pick a video generator people prefer?
- 00:05.0 — Start with a historical benchmark. Its 12 generators are study versions.
- 00:10.0 — The baseline always picks Kling 1.5. The word model reads the scene.
- 00:14.0 — Rank generators locally. MiniMax leads for this prompt.
- 00:18.0 — Now reveal the judges’ choices. This switch helped.
- 00:22.0 — Change the cuisine and rank the generators again.
- 00:25.0 — The model still favors MiniMax.
- 00:27.5 — This time the switch hurt. Both examples are illustrative.
- 00:31.5 — A different study tested 14 generators on 45 validation prompts.
- 00:36.5 — MiniLM earned 56.69% preference credit. The fixed choice earned 57.00%.
- 00:41.5 — MiniLM slightly reduced log loss against Bradley–Terry. Better forecasts did not improve selection.
- 00:46.5 — So why did picking the best clip in hindsight look so promising?
- 00:50.5 — Choosing and scoring with the same five votes gave a 15.13-point advantage.
- 00:54.5 — Separate votes reduced it to 9.61 points. Both panels still judged the same clips.
- 00:59.5 — Only one of three switches helped. More independent prompts and repeated generations come first.
- 01:04.5 — The Python workbench saves each decision before revealing evidence. Explore the source on GitHub.
