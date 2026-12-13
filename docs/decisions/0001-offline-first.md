# 0001 · Start with offline preference replay

**Accepted on 2026-12-11.**

The first question concerns choosing between known generators before seeing their outputs. VideoGen-RewardBench already records a prompt, two generator identities and a human judgment. The project has a zero-dollar budget and an available CPU machine. [Pinned input](../../data/README.md)

**Decision.** Use the official metadata CSV as an immutable local input. Develop a prompt-grouped evaluation protocol and strong generator-only baselines before training a text-conditioned router. Keep model choice and post-generation evaluation as separate operations. Use plain files, a locked Python environment and local verification.

**Consequences.** A contributor can reproduce the input inventory and run the software tests without video downloads or generation credits. Replay supports comparisons on observed clips. It leaves absolute quality, outcomes for unobserved actions, generation cost, latency and repeated-attempt variability unidentified.

**Revisit when** a research question needs pixels, repeated seeds, matched cost data or live actions and an appropriately licensed, zero-cost source can supply them. Introduce persistence and service interfaces in response to demonstrated recovery and client needs.
