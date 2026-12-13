"""Render Phase 6E tables and figures from the local verified replay."""

import csv
import json
from io import StringIO
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

from framebench.dataset import checksum, json_bytes, save

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments/runs/modern-v2/datapoint-baselines"
INK = "#162d43"
BLUE = "#196997"
TEAL = "#08786d"
OCHRE = "#a35414"


def table(dest: Path, records: list[dict]) -> None:
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    save(dest, stream.getvalue().encode())


def canvas(title: str, note: str, height: float, width: float = 8.4) -> Figure:
    fig = Figure(figsize=(width, height), dpi=155)
    FigureCanvasAgg(fig)
    fig.text(0.04, 1 - 0.32 / height, title, fontsize=15, weight="bold", color=INK)
    fig.text(0.04, 1 - 0.59 / height, note, fontsize=9.5, color=INK)
    return fig


def selection(v: dict, dest: Path) -> None:
    fig = canvas(
        "All fitted selectors chose Seedance 2.5",
        "Datapoint validation / 45 prompts in 38 groups / group means and 95% bootstrap intervals",
        4.4,
    )
    ax = fig.add_axes((0.26, 0.18, 0.68, 0.61))
    methods = ["uniform", "fixed", "head_to_head", "bradley_terry", "identity", "hindsight"]
    labels = [
        "Uniform expectation",
        "Training fixed",
        "Head-to-head",
        "Bradley–Terry",
        "Identity ablation",
        "Observed maximum",
    ]
    for i, name in enumerate(methods):
        entry = v["hindsight"] if name == "hindsight" else v["selection"][name]
        m = entry["utility"]
        lo, hi = m["ci95"]
        color = OCHRE if i == 5 else INK if i == 0 else TEAL
        ax.plot([lo, hi], [i, i], lw=2.2, color=color)
        ax.scatter(m["mean"], i, s=42, color=color, zorder=3)
        ax.text(hi + 0.009, i, f"{m['mean']:.3f}", va="center", fontsize=9, color=color)
    ax.set(
        yticks=range(6),
        yticklabels=labels,
        xlim=(0.45, 0.795),
        ylim=(5.6, -0.6),
        xlabel="Observed vote share against 13 opponents",
    )
    ax.grid(axis="x", color="#e2e9ed")
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelsize=9)
    fig.text(
        0.04,
        0.025,
        "The maximum uses the same ballots to select and score each prompt. It is hindsight only.",
        fontsize=9,
        color=OCHRE,
    )
    fig.savefig(dest)


def matrix(v: dict, names: dict, dest: Path) -> None:
    ids = list(names)
    data = np.full((len(ids), len(ids)), np.nan)
    for row in v["matchups"]:
        a, b = ids.index(row["a"]), ids.index(row["b"])
        data[a, b] = row["share_a"]
        data[b, a] = 1 - row["share_a"]
    fig = canvas(
        "How often did judges prefer the row generator?",
        "Datapoint validation / group-macro share (%) / 450 votes per matchup / train order",
        9.3,
        9.6,
    )
    ax = fig.add_axes((0.215, 0.238, 0.757, 0.665))
    cmap = LinearSegmentedColormap.from_list(
        "share", ["#954917", "#f9ead8", "#f7f9fa", "#daf1eb", "#00675f"]
    )
    ax.imshow(data, cmap=cmap, vmin=0.25, vmax=0.75, aspect="auto")
    for (i, j), x in np.ndenumerate(data):
        if i != j:
            ax.text(
                j,
                i,
                f"{100 * x:.0f}",
                fontsize=8.7,
                va="center",
                ha="center",
                color=INK if 0.303 < x < 0.697 else "white",
            )
    ax.set_xticks(range(len(ids)), names.values(), rotation=50, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(len(ids)), names.values())
    ax.tick_params(length=0, labelsize=9)
    ax.spines[:].set_visible(False)
    fig.text(
        0.04,
        0.024,
        "Brown indicates <50% and teal >50%. Cells are rounded. The diagonal has no comparison.",
        fontsize=9,
        color=INK,
    )
    fig.savefig(dest)


def calibration(v: dict, dest: Path) -> None:
    fig = canvas(
        "Do predicted vote shares match recorded choices?",
        "Datapoint validation / group-macro canonical A shares / numbers give comparison counts",
        4.9,
    )
    for i, (method, title, color) in enumerate(
        [("head_to_head", "Head-to-head", TEAL), ("bradley_terry", "Bradley–Terry", BLUE)]
    ):
        ax = fig.add_axes((0.102 + 0.46 * i, 0.19, 0.375, 0.59))
        cal = v["probability"][method]["calibration"]
        ax.plot([0.2, 0.8], [0.2, 0.8], ls="--", color="#99a5ac", lw=1.2)
        for b in cal["bins"]:
            point = (b["predicted"], b["observed"])
            ax.scatter(*point, color=color, s=34)
            ax.annotate(
                str(b["comparisons"]),
                point,
                xytext=(-6, 5),
                textcoords="offset points",
                ha="right",
                fontsize=8,
                color=color,
            )
        ax.set(
            xlim=(0.2, 0.8),
            ylim=(0.2, 0.8),
            xlabel="Mean forecast",
            ylabel="Observed share" if i == 0 else "",
        )
        ax.set_title(f"{title}   ·   ECE {cal['ece']:.4f}", size=10, color=INK, pad=9)
        ax.tick_params(labelsize=8)
        ax.spines[["right", "top"]].set_visible(False)
    fig.text(
        0.04,
        0.035,
        "Ten equal-width bins over [0, 1]. Empty bins omitted. Each comparison has ten votes.",
        fontsize=9,
        color=INK,
    )
    fig.savefig(dest)


def main() -> None:
    dest = RUNS / "first"
    evidence = ROOT / "experiments/modern-v2/datapoint"
    artifacts = {}
    for step in ("freeze", "score"):
        receipt = json.loads((dest / f"{step}_run.json").read_bytes())
        artifacts.update(receipt["artifacts"])
    for name, digest in artifacts.items():
        if checksum(dest / name) != digest or checksum(RUNS / "repeat" / name) != digest:
            raise ValueError(f"Reproduction failed for {name}")
    fit = json.loads((dest / "fit.json").read_bytes())
    val = json.loads((dest / "validation.json").read_bytes())
    inventory = json.loads((evidence / "inventory.json").read_bytes())
    display = {r["model_id"]: r["display_name"] for r in inventory["registry"]}
    ordered = sorted(fit["fixed_scores"], key=lambda m: (-fit["fixed_scores"][m], m))
    names = {m: display[m] for m in ordered}
    if any(
        s["choices"] != {"seedance-2.5": 45} for k, s in val["selection"].items() if k != "uniform"
    ):
        raise ValueError("Selection caption requires reviewed Phase 6E results")
    table(
        dest / "strength.csv",
        [
            dict(
                model_id=m,
                display_name=names[m],
                fixed_group=fit["fixed_scores"][m],
                bt_logit=fit["parameters"]["bradley_terry"]["scores"][m],
                **{k: r["means"][m] for k, r in fit["ranking"].items()},
            )
            for m in names
        ],
    )
    fixed = val["selection"]["fixed"]
    best = val["hindsight"]["utility"]
    gap = val["hindsight"]["minus"]["fixed"]
    table(
        dest / "groups.csv",
        [
            dict(
                group=g,
                prompts=val["group_prompts"][i],
                seedance=fixed["group_utility"][i],
                maximum=best["groups"][i],
                gap=gap["groups"][i],
                fixed_loo=fixed["leave_one_out"][i],
                gap_loo=gap["leave_one_out"][i],
            )
            for i, g in enumerate(val["groups"])
        ],
    )
    selection(val, dest / "selection.png")
    matrix(val, names, dest / "matrix.png")
    calibration(val, dest / "calibration.png")
    outputs = ["strength.csv", "groups.csv", "selection.png", "matrix.png", "calibration.png"]
    save(
        dest / "manifest.json",
        json_bytes(
            dict(
                reproduction=artifacts,
                runs=["first", "repeat"],
                receipts={n: checksum(dest / n) for n in ("freeze_run.json", "score_run.json")},
                render_script=checksum(Path(__file__)),
                rendered={n: checksum(dest / n) for n in outputs},
            )
        ),
    )
    print(json.dumps(dict(event="datapoint_verified", outputs=outputs)))


if __name__ == "__main__":
    main()
