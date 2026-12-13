"""Vector figures for the descriptive audit. Matplotlib is an optional extra."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from framebench.dataset import DIMS

NAMES = ("Visual quality", "Motion quality", "Text alignment", "Overall")
BLUE = "#286483"
COLORS = ("#326B8C", "#D69237", "#81948B", "#39393A")


def canvas(title: str, scope: str, size: tuple[float, float] = (7.2, 4.5)) -> tuple[Figure, Axes]:
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    fig.suptitle(title, fontsize=15, fontweight="bold")
    ax.set_title(scope, loc="left", fontsize=9, color="#4A5359", pad=12)
    ax.spines[["top", "right"]].set_visible(False)
    return fig, ax


def publish(fig: Figure, folder: Path, name: str) -> None:
    fig.savefig(
        folder / f"{name}.pdf",
        metadata={"CreationDate": None, "ModDate": None, "Creator": "FrameBench"},
    )
    plt.close(fig)


def heatmap(
    folder: Path,
    name: str,
    title: str,
    scope: str,
    names: list[str],
    values: list[list[float]],
    unit: str,
    vmax: float,
    fractional: bool,
) -> None:
    fig, ax = canvas(title, scope, (8.5, 7.4) if len(names) > 4 else (6.7, 4.8))
    im = ax.imshow(values, cmap="cividis", vmin=0, vmax=vmax)
    ax.set_xticks(range(len(names)), names, rotation=48, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(len(names)), names)
    for i, row in enumerate(values):
        for j, x in enumerate(row):
            label = "—" if np.isnan(x) else (f"{x:.0%}" if fractional else str(int(x)))
            ax.text(
                j,
                i,
                label,
                ha="center",
                va="center",
                fontsize=8,
                color="black" if np.isnan(x) or x > vmax * 0.55 else "white",
            )
    fig.colorbar(im, ax=ax, shrink=0.77, label=unit)
    publish(fig, folder, name)


def render(a: dict, coverage: dict, folder: Path, scope: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "pdf.fonttype": 42})
    models = sorted(a["models"])
    fig, ax = canvas("Unique clips by generator", scope, (7.2, 5.2))
    bars = ax.barh(models, [a["models"][m]["videos"] for m in models], color=BLUE)
    ax.bar_label(bars, padding=4, fontsize=9)
    ax.margins(x=0.12)
    ax.set_xlabel("Distinct clip paths")
    publish(fig, folder, "model_representation")
    coverage_values = []
    preference_values = []
    for m in models:
        counts = []
        prefs = []
        for n in models:
            pair = "|".join(sorted((m, n)))
            counts.append(np.nan if m == n else a["model_pair_prompt_coverage"].get(pair, 0))
            entry = a["pairwise_preferences"]["Overall"].get(pair)
            prefs.append(
                np.nan
                if not entry
                else entry["left_credit"]
                if m < n
                else 1 - entry["left_credit"]
            )
        coverage_values.append(counts)
        preference_values.append(prefs)
    heatmap(
        folder,
        "model_pair_coverage",
        "Prompts with an observed generator matchup",
        scope,
        models,
        coverage_values,
        "Distinct prompts",
        a["raw_prompts"],
        False,
    )
    heatmap(
        folder,
        "pairwise_preference",
        "Overall preference for the row generator",
        scope,
        models,
        preference_values,
        "Mean credit (tie = ½)",
        1,
        True,
    )
    fig, ax = canvas("Human preference in the original A/B order", scope)
    left = np.zeros(4)
    for label, name, color in zip(
        ("A", "B", "same", ""), ("A", "B", "Tie", "Missing"), COLORS, strict=True
    ):
        values = [a["raw_labels"][d].get(label, 0) / a["rows"] * 100 for d in DIMS]
        ax.barh(NAMES, values, left=left, color=color, label=name)
        left += values
    ax.set_xlabel("Share of raw comparisons (%)")
    ax.legend(ncols=4, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    publish(fig, folder, "preference_distributions")
    fig, ax = canvas("Ties among nonmissing human judgments", scope)
    y = [100 * a["tie_rates"][d] if a["tie_rates"][d] is not None else np.nan for d in DIMS]
    bars = ax.barh(NAMES, y, color=BLUE)
    ax.bar_label(bars, fmt="%.1f%%", padding=4)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Ties / available judgments (%)")
    publish(fig, folder, "tie_rates")
    for key, title, xlabel, ylabel, name in (
        (
            "group_size_histogram",
            "Size of leakage-control components",
            "Prompts per component",
            "Components",
            "prompt_groups",
        ),
        (
            "rows_per_prompt_histogram",
            "Recorded comparisons per prompt",
            "Rows per prompt",
            "Prompts",
            "comparisons_per_prompt",
        ),
    ):
        fig, ax = canvas(title, scope)
        hist = sorted((int(k), v) for k, v in a[key].items())
        # Categorical ticks retain rare sizes without a large empty numeric axis.
        bars = ax.bar(range(len(hist)), [v for _, v in hist], color=BLUE)
        ax.bar_label(bars, padding=3, fontsize=9)
        ax.margins(y=0.12)
        ax.set_xticks(range(len(hist)), [str(k) for k, _ in hist])
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        publish(fig, folder, name)
    agreement = []
    for d in DIMS:
        cells = []
        for e in DIMS:
            if d == e:
                cells.append(np.nan)
                continue
            pair = "|".join(sorted((d, e), key=DIMS.index))
            v = a["agreement"][pair]
            cells.append(v["equal"] / v["n"] if v.get("n") else np.nan)
        agreement.append(cells)
    heatmap(
        folder,
        "dimension_agreement",
        "Exact agreement of two preference judgments",
        scope,
        list(NAMES),
        agreement,
        "Fraction equal, including ties",
        1,
        True,
    )
    fig, ax = canvas(
        "Coverage of the frozen partitions", "All-data input inventory · outcomes excluded"
    )
    bottom = np.zeros(3)
    fields = ("rows", "prompts", "groups")
    for part, color in zip(("train", "validation", "test"), COLORS, strict=False):
        y = [100 * coverage[part][f] / sum(v[f] for v in coverage.values()) for f in fields]
        bars = ax.bar(
            ("Rows", "Prompts", "Groups"), y, bottom=bottom, color=color, label=part.title()
        )
        ax.bar_label(
            bars,
            labels=[f"{coverage[part][f]:,}" for f in fields],
            label_type="center",
            color="white" if part == "train" else "black",
        )
        bottom += y
    ax.set_ylabel("Share of release (%)")
    ax.legend(ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.10), frameon=False)
    publish(fig, folder, "partition_coverage")
