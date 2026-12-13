"""Offline pilot figures from the reviewed estimands only."""

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

PANELS = (("cv", "Training · out of fold"), ("validation", "Validation"))
POLICIES = {
    "uniform": ("Uniform", "#63717d"),
    "fixed": ("Training fixed", "#734e92"),
    "head_to_head": ("Head-to-head", "#006b94"),
    "bradley_terry": ("Bradley–Terry", "#b84b11"),
}


def render(results: dict, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    outputs = []
    for selection in (True, False):
        fig = Figure(figsize=(10, 4.3 if selection else 5.2), layout="constrained")
        FigureCanvasAgg(fig)
        axes = fig.subplots(1, 2, sharey=True)
        title = "Selection utility and 95% group intervals" if selection else "Vote calibration"
        fig.suptitle(f"Rapidata alignment  /  {title}", fontsize=15, weight="bold")
        for ax, (key, label) in zip(axes, PANELS, strict=True):
            view = results[key]
            groups = view["population"]["groups"]
            ax.set_title(f"{label} · {groups} groups", fontsize=11, pad=12)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.tick_params(axis="y", length=0)
            ax.set_axisbelow(True)
            ax.grid(axis="x", color="#dce2e8", linewidth=0.8)
            ax.xaxis.set_major_formatter(PercentFormatter(1, 0))
            if selection:
                for y, (name, (_, color)) in enumerate(POLICIES.items()):
                    summary = view["selection"][name]["utility"]
                    lo, hi = summary["ci95"]
                    ax.plot([lo, hi], [-y, -y], lw=2, color=color)
                    ax.plot(summary["mean"], -y, "o", color=color)
                    ax.text(0.718, -y, f"{summary['mean']:.1%}", va="center", ha="right")
                ax.set_yticks([0, -1, -2, -3], [v[0] for v in POLICIES.values()])
                ax.set(xlim=(0.48, 0.725), ylim=(-3.5, 0.5), xlabel="Group-macro observed share")
            else:
                ax.plot([0.3, 0.7], [0.3, 0.7], color="#88949f", ls="--", lw=1)
                ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
                for name, marker, offset in (
                    ("head_to_head", "o", 12),
                    ("bradley_terry", "s", -16),
                ):
                    text, color = POLICIES[name]
                    bins = view["probability"][name]["calibration"]["bins"]
                    xs = [b["predicted"] for b in bins]
                    ys = [b["observed"] for b in bins]
                    ax.plot(
                        xs,
                        ys,
                        marker,
                        color=color,
                        label=text,
                        markersize=9 if marker == "o" else 5,
                        markerfacecolor="none" if marker == "o" else color,
                        markeredgewidth=1.6,
                    )
                    for b, x, y in zip(bins, xs, ys, strict=True):
                        ax.annotate(
                            str(b["comparisons"]),
                            (x, y),
                            xytext=(0, offset),
                            textcoords="offset points",
                            ha="center",
                            color=color,
                            fontsize=9,
                            backgroundcolor="white",
                        )
                ax.set(xlim=(0.3, 0.7), ylim=(0.3, 0.7), xlabel="Predicted canonical A share")
                ax.legend(loc="upper left", frameon=False)
        if not selection:
            axes[0].set_ylabel("Observed canonical A share")
            fig.supxlabel(
                "Group-macro means in 10-point bins · labels count clip pairs", fontsize=10
            )
        path = folder / ("selection.png" if selection else "calibration.png")
        fig.savefig(path, dpi=135)
        outputs.append(path)
    return outputs
