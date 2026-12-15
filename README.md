# FrameBench

[Try the playground](https://soyelshyngys.github.io/FrameBench/#playground) · [Explore the votes](https://soyelshyngys.github.io/FrameBench/#benchmarks) · [Read the study](portfolio/site/report.md)

Can you choose a better video generator by reading the prompt?

I tested this by asking a model to pick a generator before showing it the
recorded human votes. The simplest competitor picked the same generator
every time. On 45 validation prompts, the text model changed three picks
and finished just behind the fixed choice.

[![A forecast for a canoe scene in FrameBench](portfolio/media/overview.jpg)](https://soyelshyngys.github.io/FrameBench/)

## Try two decisions

Open the [playground](https://soyelshyngys.github.io/FrameBench/#playground)
and try the Chinese cuisine and Western cuisine examples. Make a prediction
before revealing the votes. Changing generators helped on one and hurt on
the other.

The browser runs the historical TF-IDF model across 12 generators. You can
write your own prompt and get a ranking. Only the recorded examples have
votes to reveal. The demo runs locally in your tab and generates no video.

## Results

The table shows how much the routing model gained or lost against its
baseline. Each row uses a separate study or metric. Intervals are 95%
paired intervals in percentage points.

| Study | Comparison | Difference |
| --- | --- | ---: |
| Historical test, decisive vote accuracy | TF-IDF vs head-to-head | +0.48 [−0.29, +1.23] |
| Historical test, generator choice | TF-IDF vs fixed kling1.5 | +2.16 [−1.40, +6.29] |
| Rapidata validation, alignment | TF-IDF vs fixed veo31 | +2.05 [−0.31, +6.46] |
| Datapoint validation, overall preference | MiniLM vs fixed Seedance 2.5 | −0.31 [−0.87, +0.08] |

On Datapoint, MiniLM predicted individual votes slightly better than
Bradley–Terry. Picking the generator was a different problem. MiniLM earned
56.69% mean preference share, compared with 57.00% for Seedance 2.5.

The two newer datasets contain 1,148,689 votes, often on the same clips.
The Datapoint validation set covers only 38 prompt groups. The next useful
test needs independent votes on repeated generations of the same prompt.

[Historical results](reports/routing_v1_readout.md) · [Contemporary results](reports/modern-v2/closeout.md) · [Why the choice of judges matters](docs/case_study.md)

## Quickstart

To run the static site, serve just the site directory and open
[localhost:8877](http://127.0.0.1:8877/).

```sh
python3 -m http.server 8877 --bind 127.0.0.1 --directory portfolio/site
```

For the Python workbench, use CPython 3.12.14 and uv 0.9.8 from the
repository root. If you plan to verify the public checkout, run the
[first integrity check](docs/distribution.md#public-repository-checks)
before installing anything.

```sh
uv sync --locked --python 3.12.14 --extra routing --no-dev
.venv/bin/python scripts/workbench.py serve
```

Open [localhost:8765](http://127.0.0.1:8765/) and search for *Western
cuisine* under **Historical routing v1**. Save a prediction, reveal the
votes, then reopen it in **Run history**. The browser, command line and
[local MCP tools](docs/mcp.md) share the workbench’s SQLite database.

The public checkout includes 47 historical validation replays, the
completed historical test results and summaries of the newer studies.
Contemporary inference requires separately authorized model files.

[Walkthrough](docs/walkthrough.md) · [Architecture](docs/architecture.md) · [Reproduce the experiments](docs/reproducing.md) · [Verification and installation](docs/distribution.md)

Original software is licensed under [Apache 2.0](LICENSE). See the
[data and model credits](THIRD_PARTY.md) for source licenses and exclusions.
