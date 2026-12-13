"""Compact validation figures from the frozen Phase 3B results."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render(result: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    paired = result["pairs"]["lexical_minus"]["group"]
    names = ["head_to_head", "identity", "bradley_terry", "zero_text"]
    deltas = [paired[n]["accuracy"] for n in names]
    fig, ax = plt.subplots(figsize=(7, 3.1), layout="constrained")
    for i, r in enumerate(deltas):
        lo, hi = np.array(r["ci95"]) * 100
        ax.plot([lo, hi], [i, i], lw=2, color="#246681")
        ax.scatter(r["estimate"] * 100, i, s=36, color="#18465f", zorder=3)
    ax.set_yticks(range(4), ["Head-to-head", "Identity ablation", "Bradley–Terry", "Zero text"])
    ax.invert_yaxis()
    ax.axvline(0, ls="--", lw=1, color="0.42")
    ax.set_xlabel("Lexical minus reference accuracy (percentage points)")
    ax.set_title("Decisive Overall preferences on validation groups", loc="left", weight="bold")
    ax.text(
        0,
        1.01,
        "39 groups  ·  Group-macro accuracy  ·  Paired 95% intervals",
        transform=ax.transAxes,
        fontsize=9,
        va="bottom",
    )
    ax.set_title(ax.get_title(loc="left"), loc="left", pad=22, weight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "decisive_accuracy.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    s = result["slates"]
    deltas = [r["delta"] for r in s["changed"]] + [0.0] * (s["prompts"] - len(s["changed"]))
    x, counts = np.unique(np.round(np.array(deltas) * 22).astype(int), return_counts=True)
    fig, ax = plt.subplots(figsize=(6.4, 3.3), layout="constrained")
    ax.bar(x / 22, counts, width=0.029, color="#246681")
    for k, c in zip(x, counts, strict=True):
        ax.text(k / 22, c, str(c), ha="center", va="bottom")
    ax.set(xlabel="Lexical minus fixed observed utility per prompt", ylabel="Complete slates")
    ax.set_ylim(0, max(counts) * 1.18)
    ax.set_xticks(x / 22, [f"{k / 22:+.2f}" if k else "0" for k in x], rotation=30)
    ax.set_title(
        "Generator selection on complete validation slates", loc="left", weight="bold", pad=22
    )
    ax.text(
        0,
        1.01,
        f"{s['prompts']} equal-weight prompts  ·  {s['groups']} groups  ·  Half credit for ties",
        transform=ax.transAxes,
        fontsize=9,
        va="bottom",
    )
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "slate_changes.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
