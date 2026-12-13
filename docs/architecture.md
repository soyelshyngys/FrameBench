# FrameBench 0.2 · implemented system

One Python service owns the meaning of a decision. The adapters share its operations and can open the same local SQLite file. The research pipelines produced frozen inputs before release. No request fits a model or calls a provider.

```mermaid
flowchart TD
    P["Original text or validation case"] --> Web["Workbench · loopback HTTP"]
    P --> CLI["CLI"]
    P --> MCP["Agent · MCP stdio"]
    Web & CLI & MCP --> Core["Shared application core · Workbench"]
    Core --> Input["Prompt + study-specific generator IDs"]
    Input --> Lex["TF-IDF · frozen vocabulary and IDF"]
    Input --> Enc["Authorized MiniLM CPU worker · 384"]
    Enc --> PCA["Frozen training PCA · 16"]
    Lex & PCA --> Pair["Generator-specific linear scores and logistic pair forecasts"]
    Pair --> Rank["Rank by v1 scores or mean Datapoint forecast"]
    Input --> Fixed["Training-fixed kling1.5 or Seedance 2.5"]
    Rank & Fixed --> Save["1 · Save both policies and provenance"]
    Save --> DB[("SQLite · immutable decisions and separate reveals")]
    Core --> Request["2 · Explicit reveal by run ID"]
    Request --> DB
    DB -->|saved validation decision| Read["Check membership, digests and complete slate"]
    Historical["Historical Overall annotations"] --> Read
    Modern["Authorized Datapoint validation votes"] --> Read
    Read -->|3 · persist first assessment| DB
    DB -->|selected historical IDs| Cache["Optional verified original MP4 cache"]
    Cache -->|local byte ranges| Web
    Core --> Study["Read-only results · historical test and contemporary validation"]
```

## Contracts

- [Workbench](../src/framebench/workbench/service.py) restores historical fits and creates a fresh decision for each request. The historical matchup conditions on decisive Overall labels. Rank scores order generators. Recorded utility needs all 66 edges with ties retained. [V1 manifest](../experiments/workbench-v1/manifest.json)
- [Datapoint adapter](../src/framebench/workbench/contemporary.py) verifies the source registry, independent baseline fits, vocabulary, coefficients, PCA and optional worker. MiniLM receives text over stdin. Truncation is at 256 tokens, followed by masked mean pooling, normalization, projection and normalization. Each generator faces 13 opponents. A missing artifact disables its path. Rapidata has no live inference path.
- The [release summary](../experiments/workbench-v2/summaries.json) contains approved aggregate fields. Its digest is checked before display. The maintainer check compares both projections to archived validation results. The historical test viewer reads the completed, separate [routing v1 study](../reports/routing_v1_readout.md).
- A decision can survive process restart before reveal. A replay checks the saved run and records a separate assessment once. Free text has no assessment. A shared selection refers to one recording. [Clip verification](video_pack.md) is optional. The [MCP adapter](mcp.md) exposes metadata and identifiers to a client that chooses the order of operations. A connected agent may transmit tool results outside the machine. Keep gated data local.

Live generation, clip grading, retry logic, economic optimization and provider mapping are outside this architecture.
