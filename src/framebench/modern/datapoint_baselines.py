"""Development-only Datapoint baselines and training-fold selection."""

import json
from collections import defaultdict
from dataclasses import asdict
from itertools import combinations
from pathlib import Path

import numpy as np

from framebench.baselines import Model, fit_bt, weights
from framebench.dataset import checksum
from framebench.modern.datapoint_export import allowed
from framebench.modern.interactions import fit_interactions, predict
from framebench.modern.lexical_eval import assess
from framebench.modern.pilot import folds, population
from framebench.modern.preferences import Vote, edges, fit, fixed_policy, forecast, require


def load_votes(folder: Path, split: dict, exports: dict, part: str) -> list[Vote]:
    members = allowed(split, part)
    path = folder / f"{part}.jsonl"
    if checksum(path) != exports[part]["votes_sha256"]:
        raise ValueError("Development export checksum mismatch")
    rows = [Vote(**json.loads(line)) for line in path.read_bytes().splitlines()]
    require(rows, part)
    graphs = edges(rows, split["primary"])
    if set(graphs) != members.keys() or any(
        r.group != members[r.prompt] or r.total != 10 for r in rows
    ):
        raise ValueError("Development membership or vote count mismatch")
    counts = population(rows)
    coverage = split["coverage"][part]
    if (
        counts["prompts"] != coverage["primary_complete"]
        or counts["groups"] != coverage["eligible_groups"]
        or counts["comparisons"] != coverage["primary_edges"]
        or counts["comparisons"] != counts["model_edges"]
        or counts["clips"] != len(members) * len(split["primary"])
    ):
        raise ValueError("Expected one complete primary slate per eligible prompt")
    return sorted(rows)


def balanced_models(train: list[Vote], registry: list[str], cfg: dict) -> dict[str, Model]:
    """Fractional counts, one mass per family, scaled back to the raw vote total."""
    require(train, "train")
    edges(train, registry)
    if len({r.total for r in train}) != 1:
        raise ValueError("Balanced sensitivity requires constant votes per comparison")
    mass = weights([r.prompt for r in train], [r.group for r in train], "group")
    counts = defaultdict(lambda: np.zeros(2))
    for row, factor in zip(train, mass / mass.mean(), strict=True):
        counts[row.pair] += factor * np.array([row.wins, row.losses])
    pairs = defaultdict(dict)
    for (a, b), v in counts.items():
        pairs[a][b] = ((v + 1) / (v.sum() + 2)).tolist()
    scores, diagnostics = fit_bt(dict(counts), cfg)
    return {
        "h2h_group": Model("head_to_head", "group", registry, {}, dict(pairs), {"beta": [1, 1]}),
        "bt_group": Model("bradley_terry", "group", registry, scores, {}, diagnostics),
    }


def panel(train: list[Vote], registry: list[str], cfg: dict, *, sensitivity: bool = False) -> dict:
    best, strengths = fixed_policy(train, registry)
    models = fit(train, registry, cfg)
    models["uniform"] = Model("uniform", "none", registry, {}, {}, {})
    router, diagnostics = fit_interactions(
        train, {r.prompt: "" for r in train}, registry, cfg, None
    )
    scores = dict(zip(registry, router.coefficients[:, 0].tolist(), strict=True))
    models["identity"] = Model("bradley_terry", "votes", registry, scores, {}, diagnostics)
    if sensitivity:
        models.update(balanced_models(train, registry, cfg))
    decisions = {"fixed": {"selected": best}}
    for name, model in models.items():
        decisions[name] = predict(model)
        for (a, b), q in zip(combinations(registry, 2), decisions[name]["q"], strict=True):
            if abs(q + model.predict(b, a)[0][0] - 1) > 1e-12:
                raise ArithmeticError("Reverse orientation mismatch")
    bt, ablation = decisions["bradley_terry"], decisions["identity"]
    parity = float(np.max(np.abs(np.subtract(bt["q"], ablation["q"]))))
    if parity > cfg["probability_tolerance"] or bt["selected"] != ablation["selected"]:
        raise ArithmeticError("Identity fit differs from Bradley–Terry")
    return dict(
        population=population(train),
        bt_l2=cfg["bt_l2"],
        max_probability_difference=parity,
        parameters={k: asdict(m) for k, m in models.items()},
        fixed_scores=strengths,
        ranking={k: forecast(m) for k, m in models.items() if k != "uniform"},
        predictions=decisions,
    )


def cross_validate(train: list[Vote], registry: list[str], cfg: dict) -> dict:
    assignment = folds(train, cfg)
    trials = {}
    for penalty in cfg["penalties"]:
        held_predictions = {}
        details = []
        for index in range(cfg["folds"]):
            sample = [r for r in train if assignment[r.group] != index]
            held = [r for r in train if assignment[r.group] == index]
            fit_result = panel(sample, registry, cfg | {"bt_l2": penalty})
            held_predictions.update({r.prompt: fit_result["predictions"] for r in held})
            details.append(
                dict(
                    fold=index,
                    training=fit_result["population"],
                    held=population(held),
                    predictions=fit_result["predictions"],
                    max_probability_difference=fit_result["max_probability_difference"],
                )
            )
        metrics = assess(train, registry, cfg, held_predictions, "train", challenger="fixed")
        trials[penalty] = dict(folds=details, oof=metrics)

    def criterion(l2: int) -> tuple[float, int]:
        value = trials[l2]["oof"]["selection"]["bradley_terry"]["utility"]["mean"]
        return round(value, 12), l2

    return dict(group_to_fold=assignment, trials=trials, selected=max(trials, key=criterion))
