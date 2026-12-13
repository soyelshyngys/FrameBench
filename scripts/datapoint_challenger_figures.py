"""Check both Phase 6F runs, export influence diagnostics and render reviewed results."""

import json
from pathlib import Path

import numpy as np
from datapoint_challengers import RUNS, baseline, check, read
from datapoint_figures import BLUE, INK, OCHRE, TEAL, canvas, table
from matplotlib.ticker import PercentFormatter

from framebench.baseline_evaluation import group_draws
from framebench.dataset import checksum, json_bytes, save
from framebench.modern.lexical_eval import paired

LABELS = {"fixed": "Fixed", "lexical": "TF-IDF", "semantic": "MiniLM"}
COLORS = {"fixed": INK, "lexical": TEAL, "semantic": BLUE}


def selection(cv: dict, v: dict, path: Path) -> None:
    fig = canvas(
        "Prompt features did not improve selection",
        "Datapoint AI / Paired change from training-fixed Seedance 2.5 in percentage points",
        4.35,
    )
    ax = fig.add_axes([0.27, 0.23, 0.66, 0.53])
    ax.axvline(0, color=INK, lw=1, ls="--")
    ax.axvline(1, color=OCHRE, lw=1, ls=":")
    for i, kind in enumerate(("lexical", "semantic")):
        trial = cv["results"][kind]
        oof = trial["scores"][str(trial["selected"])]["contrasts"]["fixed"]
        for j, d in enumerate([oof, v["contrasts"][kind]["fixed"]]):
            y = i + 2.5 * j
            lo, hi = np.array(d["ci95"]) * 100
            ax.plot([lo, hi], [y, y], lw=2, color=COLORS[kind])
            ax.scatter(100 * d["mean"], y, s=50, color=COLORS[kind], zorder=3)
            ax.text(hi + 0.08, y, f"{100 * d['mean']:+.2f}", va="center", color=INK, fontsize=9)
    ax.set_yticks(
        [0, 1, 2.5, 3.5],
        [
            "OOF / TF-IDF",
            "OOF / MiniLM",
            "Validation / TF-IDF",
            "Validation / MiniLM",
        ],
    )
    ax.set(xlim=(-1.35, 1.14), ylim=(4, -0.5), xticks=[-1, -0.5, 0, 0.5, 1])
    ax.grid(axis="x", color="#e4eaef", lw=0.7)
    ax.tick_params(length=0, pad=6, labelsize=9)
    ax.spines[:].set_visible(False)
    fig.text(
        0.04,
        0.105,
        "Group means and 95% bootstrap intervals. OOF uses 186 training groups after tuning.",
        color=INK,
        fontsize=9,
    )
    fig.text(
        0.04,
        0.048,
        "Validation uses 38 groups. Dotted line marks the +1 point development threshold.",
        color=OCHRE,
        fontsize=9,
    )
    fig.savefig(path)


def calibration(v: dict, path: Path) -> None:
    fig = canvas(
        "Forecast and observed vote shares",
        "Datapoint validation / 38 groups / 4,095 comparisons per model / 10 choices per pair",
        4.95,
    )
    for i, name in enumerate(("lexical", "semantic")):
        ax = fig.add_axes([0.1 + 0.465 * i, 0.2, 0.38, 0.565])
        cal = v["probability"][name]["calibration"]
        ax.plot([0.28, 0.72], [0.28, 0.72], lw=1, ls="--", color="#81909b")
        for b in cal["bins"]:
            point = b["predicted"], b["observed"]
            ax.scatter(*point, s=37, color=COLORS[name])
            ax.annotate(
                str(b["comparisons"]),
                point,
                xytext=(-7, 4),
                textcoords="offset points",
                fontsize=9,
                ha="right",
                color=COLORS[name],
            )
        ax.set(
            xlim=(0.28, 0.72),
            ylim=(0.28, 0.72),
            xlabel="Forecast",
            ylabel="Observed" if i == 0 else "",
        )
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
        ax.set_title(f"{LABELS[name]}    ·    ECE {cal['ece']:.4f}", color=INK, fontsize=11, pad=9)
    fig.text(
        0.04,
        0.04,
        "Canonical A, group-macro weights. Labels give comparison counts in occupied deciles.",
        fontsize=9,
        color=INK,
    )
    fig.savefig(path)


def exports(dest: Path, v: dict) -> None:
    columns = []
    for i, g in enumerate(v["groups"]):
        row = dict(group=g, prompts=v["group_prompts"][i])
        for k in LABELS:
            row[k] = v["selection"][k]["group_utility"][i]
            if k != "fixed":
                d = v["contrasts"][k]["fixed"]
                row[k + "_change"] = d["groups"][i]
                row[k + "_loo"] = d["leave_one_out"][i]
                row[k + "_judge_change"] = v["balanced"][k]["minus_fixed"]["groups"][i]
        columns.append(row)
    table(dest / "groups.csv", columns)
    rows = []
    for category, record in v["categories"].items():
        for name in LABELS:
            selection = record["selection"][name]
            stats = selection["utility"]
            rows.append(
                dict(
                    category=category,
                    policy=name,
                    prompts=record["population"]["prompts"],
                    groups=record["population"]["groups"],
                    utility=stats["mean"],
                    lo=stats["ci95"][0],
                    hi=stats["ci95"][1],
                    choices=json.dumps(selection["choices"], sort_keys=True),
                )
            )
    table(dest / "categories.csv", rows)


def main() -> None:
    first = RUNS / "first"
    v = read(first / "validation.json")
    cv = read(first / "cv.json")
    receipt = read(first / "freeze.json")
    matches = receipt["files"] | {
        "freeze.json": checksum(first / "freeze.json"),
        "validation.json": checksum(first / "validation.json"),
    }
    baseline_hashes = read(baseline.EVIDENCE / "manifest.json")["reproduction"]
    runs = {}
    for mode in ("first", "repeat"):
        folder = RUNS / mode
        for n, h in matches.items():
            check(folder / n, h)
        for n, h in baseline_hashes.items():
            check(folder / "controls" / n, h)
        runs[mode] = {}
        for action in ("freeze", "score"):
            run = read(folder / f"{action}_run.json")
            for n, h in run["artifacts"].items():
                check(folder / n, h)
            for n, h in run["sources"].items():
                check(baseline.ROOT / n, h)
            runs[mode][action] = dict(revision=run["revision"], seconds=run["seconds"])
    if v["candidate"] is not None or any(
        v["contrasts"][k]["fixed"]["mean"] > 0 for k in ("lexical", "semantic")
    ):
        raise ValueError("Review figure captions for changed results")
    selection(cv, v, first / "selection.png")
    calibration(v, first / "calibration.png")
    exports(first, v)
    _, draws = group_draws(v["groups"], 62026, 5000)
    group_delta = {
        k: paired(
            np.subtract(
                v["selection"][k + "_group"]["group_utility"],
                v["selection"]["fixed"]["group_utility"],
            ),
            draws,
        )
        for k in ("lexical", "semantic")
    }
    outputs = [
        "selection.png",
        "calibration.png",
        "groups.csv",
        "categories.csv",
        "freeze_run.json",
        "score_run.json",
    ]
    manifest = dict(
        matches=matches,
        baseline_reproduced=baseline_hashes,
        run_metadata=runs,
        reports={n: checksum(first / n) for n in outputs},
        render_script=checksum(Path(__file__)),
        plot_helpers=checksum(Path(__file__).with_name("datapoint_figures.py")),
        equal_group_minus_fixed=group_delta,
    )
    save(first / "manifest.json", json_bytes(manifest))
    print(json.dumps(dict(event="datapoint_replays_verified", files=len(matches))))


if __name__ == "__main__":
    main()
