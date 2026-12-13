"""Render the archived development contrasts without any fit or source data."""

import json
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from framebench.dataset import checksum

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "experiments/modern-v2/rapidata/lexical"
OUT = ROOT / "reports/modern-v2/figures"
BLUE = "#006b94"
ORANGE = "#ad4814"


def panel(title: str) -> tuple[Figure, list]:
    fig = Figure(figsize=(10, 4.35), layout="constrained")
    FigureCanvasAgg(fig)
    fig.suptitle(title, fontsize=14, weight="bold")
    axes = list(fig.subplots(1, 2, sharey=True))
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#e3e6e8")
        ax.axvline(0, lw=1, color="#394b58")
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    return fig, axes


def render(cv: dict, val: dict) -> None:
    fig, axes = panel("Rapidata alignment  /  Lexical minus comparator")
    names = ["fixed", "head_to_head", "bradley_terry", "identity", "uniform"]
    for ax, view, title in zip(
        axes, (cv, val), ("Training OOF · 28 groups", "Validation · 6 groups"), strict=True
    ):
        ax.set_title(title, pad=10, fontsize=11)
        for i, name in enumerate(names):
            c = view["contrasts"][name]
            color = BLUE if i == 0 else "#445665"
            ax.plot([100 * v for v in c["ci95"]], [-i, -i], color=color, lw=2.2)
            ax.plot(100 * c["mean"], -i, "o", color=color)
            ax.text(21, -i, f"{100 * c['mean']:+.2f}", ha="right", va="center", color=color)
        ax.set_yticks(
            [0, -1, -2, -3, -4],
            ["Training fixed", "Head-to-head", "Bradley–Terry", "Matched identity", "Uniform"],
        )
        ax.set(xlim=(-8, 22), ylim=(-4.5, 0.5), xticks=[-5, 0, 5, 10, 15])
    fig.supxlabel(
        "Group-macro utility difference in percentage points · paired 95% bootstrap intervals",
        fontsize=10,
    )
    fig.savefig(OUT / "lexical_intervals.png", dpi=130)

    fig, axes = panel("Rapidata validation  /  How much does each group matter?")
    for ax, name, label in zip(
        axes, ("fixed", "identity"), ("training fixed", "matched identity"), strict=True
    ):
        c = val["contrasts"][name]
        ax.set_title("Lexical minus " + label, fontsize=11, pad=10)
        for j, (field, marker, color, text) in enumerate(
            (
                ("groups", "o", BLUE, "Group alone"),
                ("leave_one_out", "s", ORANGE, "Other five groups"),
            )
        ):
            ax.plot(
                [100 * v for v in c[field]],
                [-i + 0.1 - 0.2 * j for i in range(6)],
                marker,
                color=color,
                label=text,
                ms=6,
            )
        ax.set_yticks(
            [0, -1, -2, -3, -4, -5],
            [
                f"{g[:8]}  (n={n})"
                for g, n in zip(val["groups"], val["group_prompts"], strict=True)
            ],
        )
        ax.set(xlim=(-15, 15), ylim=(-6.4, 0.55), xticks=[-10, -5, 0, 5, 10])
        ax.legend(loc="lower center", frameon=False, fontsize=9, ncol=2)
    fig.supxlabel(
        "Utility difference in percentage points · n counts prompts · predictions held fixed",
        fontsize=10,
    )
    fig.savefig(OUT / "lexical_groups.png", dpi=130)


def main() -> None:
    manifest = json.loads((DATA / "manifest.json").read_bytes())
    for f, key in (("results", "results_sha256"), ("freeze", "freeze_sha256")):
        if checksum(DATA / (f + ".json")) != manifest[key]:
            raise ValueError("Unverified report inputs")
    if (
        checksum(DATA / "cv.json")
        != json.loads((DATA / "freeze.json").read_bytes())["frozen"]["cv"]
    ):
        raise ValueError("Unexpected training results")
    cv = json.loads((DATA / "cv.json").read_bytes())
    results = json.loads((DATA / "results.json").read_bytes())
    OUT.mkdir(exist_ok=True, parents=True)
    render(cv["scores"][str(cv["selected_l2"])], results["votes"])
    print(
        json.dumps(
            dict(
                event="lexical_figures",
                hashes={p.name: checksum(p) for p in sorted(OUT.glob("lexical_*.png"))},
            )
        )
    )


if __name__ == "__main__":
    main()
