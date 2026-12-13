"""Validation-only figures for the preregistered prompt-weighted metrics."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from framebench.figures import publish

LABELS = {
    "uniform": "Uniform",
    "global": "Global win rate",
    "head_to_head": "Head-to-head",
    "bradley_terry": "Bradley–Terry",
}


def render(results: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "pdf.fonttype": 42})
    fig, axs = plt.subplots(2, 2, figsize=(9.2, 8), layout="constrained", sharex=True, sharey=True)
    fig.suptitle(
        "Reliability of decisive overall preference predictions\n"
        "Validation · equal eligible prompt weight",
        fontsize=15,
    )
    for (name, title), ax in zip(LABELS.items(), axs.flat, strict=True):
        rows = results["binary"]["models"][name]["reliability"]
        occupied = [r for r in rows if r["count"]]
        ax.plot([0, 1], [0, 1], linestyle="--", color="#999999", linewidth=1)
        ax.scatter(
            [r["confidence"] for r in occupied],
            [r["observed"] for r in occupied],
            s=[30 + 250 * r["mass"] for r in occupied],
            color="#286483",
            alpha=0.8,
        )
        ax.set_title(title, loc="left")
        ax.set(xlim=(-0.04, 1.04), ylim=(-0.04, 1.04))
        counts = "  ".join(str(r["count"]) for r in rows)
        ax.set_xlabel("Bin counts (low → high)\n" + counts, fontsize=8)
    fig.supxlabel("Predicted probability of canonical A winning")
    fig.supylabel("Observed share of canonical A wins")
    publish(fig, folder, "binary_reliability")
    cm = results["three_class"]["models"]["three_class"]["confusion_prompt_mass"]
    fig, ax = plt.subplots(figsize=(6, 5), layout="constrained")
    fig.suptitle("Three-class overall preference\nValidation · equal eligible prompt weight")
    im = ax.imshow(cm, cmap="cividis", vmin=0, vmax=max(map(max, cm)))
    raw = results["three_class"]["models"]["three_class"]["confusion_rows"]
    for i in range(3):
        for j in range(3):
            ax.text(
                j,
                i,
                f"{cm[i][j]:.1%}\n(n={raw[i][j]:.0f})",
                ha="center",
                va="center",
                color="black" if cm[i][j] > 0.55 * max(map(max, cm)) else "white",
            )
    ax.set_xticks(range(3), ["A", "B", "Tie"])
    ax.set_yticks(range(3), ["A", "B", "Tie"])
    ax.set(xlabel="Predicted class", ylabel="Human preference")
    fig.colorbar(im, ax=ax, label="Fraction of total weighted mass")
    publish(fig, folder, "three_class_confusion")
    fig, ax = plt.subplots(figsize=(7.4, 4.2), layout="constrained")
    s = results["slates"]
    keys = ("uniform", "training_utility", "retrospective_max")
    arms = s["selections"]
    labels = (
        "Uniform expectation",
        "Training-selected " + arms["training_utility"],
        "Retrospective maximum",
    )
    for i, k in enumerate(keys):
        v = s["views"]["prompt"][k]
        ax.plot(v["ci95"], [i, i], linewidth=2, color="#286483")
        ax.scatter(v["estimate"], i, s=42, color="#286483")
    ax.set_yticks(range(3), labels)
    ax.set(xlim=(0, 1), ylim=(-0.6, 2.6), xlabel="Observed mean credit against 11 opponents")
    ax.set_title(
        "Complete-slate selection utility\nValidation · equal prompt weight · 95% group intervals"
    )
    publish(fig, folder, "slate_utility")
