"""Prompt-specific predictions under the Phase 6B complete-slate estimands."""

from collections import Counter
from itertools import combinations

import numpy as np

from framebench.baseline_evaluation import group_draws
from framebench.modern.pilot import calibration, estimate, population
from framebench.modern.preferences import Vote, edges, losses, require, utility


def paired(change: np.ndarray, draws: np.ndarray) -> dict:
    return estimate(change, draws) | dict(
        groups=change.tolist(),
        leave_one_out=((change.sum() - change) / (len(change) - 1)).tolist()
        if len(change) > 1
        else [],
    )


def assess(
    rows: list[Vote],
    registry: list[str],
    cfg: dict,
    predictions: dict,
    part: str,
    challenger: str = "lexical",
    identity: str = "identity",
) -> dict:
    require(rows, part)
    graphs = edges(rows, registry)
    prompts = sorted(graphs)
    pairs = list(combinations(sorted(registry), 2))
    keys = predictions[prompts[0]].keys()
    if set(prompts) != set(predictions) or any(predictions[p].keys() != keys for p in prompts):
        raise ValueError("Prediction coverage mismatch")
    owner = {r.prompt: r.group for r in rows}
    groups = sorted(set(owner.values()))
    _, draws = group_draws(groups, cfg["seed"], cfg["bootstrap_replicates"])
    idx = np.array([groups.index(owner[p]) for p in prompts])
    sizes = np.bincount(idx)

    def group_mean(values: np.ndarray) -> np.ndarray:
        return np.bincount(idx, weights=values) / sizes

    observed = [utility(graphs[p], registry) for p in prompts]
    selections = {}
    credits = {}
    actions = {}
    for name in sorted(keys):
        chosen = [predictions[p][name]["selected"] for p in prompts]
        if name != "uniform" and any(m not in registry for m in chosen):
            raise ValueError("Unsupported selection")
        actions[name] = np.array(chosen)
        credit = np.array(
            [float(u[m]) if m is not None else 0.5 for u, m in zip(observed, chosen, strict=True)]
        )
        credits[name] = credit
        means = group_mean(credit)
        selections[name] = dict(
            utility=estimate(means, draws),
            group_utility=means.tolist(),
            prompt_macro=float(credit.mean()),
            choices=dict(Counter(chosen)) if name != "uniform" else {},
        )
    contrasts = {}
    for name in selections:
        if name == challenger:
            continue
        delta = credits[challenger] - credits[name]
        result = paired(group_mean(delta), draws)
        if name != "uniform":
            changed = np.flatnonzero(actions[challenger] != actions[name])
            result.update(
                switches=len(changed),
                gains=int((delta > 0).sum()),
                losses=int((delta < 0).sum()),
                neutral=int((delta[changed] == 0).sum()),
                changed={prompts[i]: float(delta[i]) for i in changed},
            )
        contrasts[name] = result

    # Each group contributes one unit across prompts, edges, then clip pairs.
    positions = {p: i for i, p in enumerate(prompts)}
    columns = {pair: j for j, pair in enumerate(pairs)}
    row_group = idx[[positions[r.prompt] for r in rows]]
    mass = 1 / (
        sizes[row_group] * len(pairs) * np.array([len(graphs[r.prompt][r.pair]) for r in rows])
    )
    if not np.allclose(np.bincount(row_group, weights=mass), 1.0):
        raise ValueError("Group masses must be equal")
    totals = np.array([r.total for r in rows])
    shares = np.array([r.wins / r.total for r in rows])
    probability = {}
    stats = {}
    for name in sorted(keys - {"fixed"}):
        if any(len(predictions[p][name]["q"]) != len(pairs) for p in prompts):
            raise ValueError("Missing pair prediction")
        q = np.array([predictions[r.prompt][name]["q"][columns[r.pair]] for r in rows])
        values = np.array([losses(r, y) for r, y in zip(rows, q, strict=True)])
        entry = dict(calibration=calibration(q, shares, mass, totals, cfg["calibration_bins"]))
        for metric, v in zip(("log_loss", "brier"), values.T, strict=True):
            means = np.bincount(row_group, weights=mass * v)
            stats[name, metric] = means
            entry[metric] = estimate(means, draws) | dict(
                vote_micro=float(np.average(v, weights=totals))
            )
        probability[name] = entry
    for name, entry in probability.items():
        for metric in ("log_loss", "brier"):
            entry[metric]["minus_identity"] = estimate(
                stats[name, metric] - stats[identity, metric], draws
            )
    return dict(
        groups=groups,
        group_prompts=sizes.tolist(),
        population=population(rows),
        selection=selections,
        probability=probability,
        contrasts=contrasts,
    )


def recommendation(cv: dict, val: dict, sensitivity: dict) -> str:
    def beats(view: dict, other: str) -> bool:
        return view["contrasts"][other]["mean"] > 1e-12

    def signal(view: dict) -> bool:
        return (
            beats(view, "identity")
            and view["probability"]["lexical"]["log_loss"]["minus_identity"]["mean"] < 0
        )

    diff = val["contrasts"]["identity"]
    switches = diff["gains"] > diff["losses"] and sum(x > 0 for x in diff["groups"]) >= 2
    strong = all(
        beats(v, name)
        for v in (cv, val)
        for name in ("fixed", "identity", "head_to_head", "bradley_terry")
    )
    robust = all(
        val["contrasts"][name]["ci95"][0] > 0 and min(val["contrasts"][name]["leave_one_out"]) > 0
        for name in ("fixed", "identity")
    )
    if (
        switches
        and strong
        and robust
        and beats(sensitivity, "identity")
        and beats(sensitivity, "fixed")
    ):
        return "A"
    if switches and signal(cv) and signal(val) and beats(sensitivity, "identity"):
        return "B"
    return "C"
