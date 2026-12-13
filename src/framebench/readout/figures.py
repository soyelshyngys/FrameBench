"""Render the registered test contrasts and complete-slate influence diagnostic."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def render(r: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 1, figsize=(6.6, 4.7), layout="constrained")
    p = r["pairs"]
    s = r["slates"]
    items = [
        (
            p["lexical_minus"]["group"]["head_to_head"]["accuracy"],
            "Primary · Group-macro decisive accuracy",
            "Lexical minus head-to-head (percentage points)",
            100,
        ),
        (
            s["lexical_minus"]["fixed"],
            "Secondary · Prompt-weighted complete-slate credit",
            "Lexical minus fixed generator (utility units)",
            1,
        ),
    ]
    for ax, (d, title, label, scale) in zip(axes, items, strict=True):
        lo, hi = [v * scale for v in d["ci95"]]
        ax.plot([lo, hi], [0, 0], lw=3, color="#28617b")
        ax.scatter(d["estimate"] * scale, 0, color="#174760", s=46, zorder=3)
        ax.axvline(0, ls="--", lw=1, color="0.4")
        if scale == 100:
            ax.axvline(2, color="#8e531a", ls=":", lw=1.2, label="Registered +2 pp target")
            ax.legend(frameon=False, loc="upper right", fontsize=8)
        ax.set(yticks=[], ylim=(-1, 1), xlabel=label, title=title)
        ax.spines[["top", "left", "right"]].set_visible(False)
    fig.suptitle(
        "Routing v1 · Reserved test groups\nPaired effects with 95% group-bootstrap intervals",
        fontsize=13,
    )
    fig.savefig(out / "test_contrasts.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    xs = sorted(s["influence"]["leave_one_out"].values())
    fig, ax = plt.subplots(figsize=(6.6, 3.4), layout="constrained")
    ax.scatter(range(1, len(xs) + 1), xs, color="#28617b", s=23)
    ax.axhline(0, ls="--", lw=1, color="0.4")
    ax.axhline(
        s["lexical_minus"]["fixed"]["estimate"], color="#8e531a", label="All eligible groups"
    )
    ax.set(
        title="Routing v1 test · Complete-slate selection influence",
        xlabel="Omitted group, ordered by remaining utility difference",
        ylabel="Lexical minus fixed mean utility",
    )
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "test_influence.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
