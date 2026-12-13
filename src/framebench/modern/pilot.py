"""Paired group-level assessment of identity policies on development data."""

import random
from collections import Counter
from dataclasses import asdict
from statistics import mean

import numpy as np

from framebench.baseline_evaluation import group_draws, interval
from framebench.baselines import Model, weights
from framebench.modern.preferences import (
    Vote,
    edges,
    fit,
    fixed_policy,
    forecast,
    losses,
    require,
    utility,
)


def population(rows: list[Vote]) -> dict:
    return dict(
        groups=len({r.group for r in rows}),
        prompts=len({r.prompt for r in rows}),
        clips=len({c for r in rows for c in (r.clip_a, r.clip_b)}),
        model_edges=len({(r.prompt, r.pair) for r in rows}),
        comparisons=len(rows),
        votes=sum(r.total for r in rows),
        votes_per_comparison=dict(sorted(Counter(r.total for r in rows).items())),
        raw_ties=sum(r.wins == r.losses for r in rows),
    )


def folds(rows: list[Vote], cfg: dict) -> dict[str, int]:
    require(rows, "train")
    sizes = Counter({r.prompt: r.group for r in rows}.values())
    n = cfg["folds"]
    if n < 2 or len(sizes) < n:
        raise ValueError("Not enough groups for grouped cross-validation")
    groups = sorted(sizes)
    random.Random(cfg["seed"]).shuffle(groups)
    loads = [0] * n
    count = [0] * n
    capacity = (len(groups) + n - 1) // n
    result = {}
    for group in sorted(groups, key=sizes.get, reverse=True):
        f = min(
            (i for i in range(n) if count[i] < capacity), key=lambda i: (loads[i], count[i], i)
        )
        result[group] = f
        count[f] += 1
        loads[f] += sizes[group]
    return result


def train_policies(rows: list[Vote], registry: list[str], cfg: dict) -> dict:
    best, scores = fixed_policy(rows, registry)
    models = {"uniform": Model("uniform", "none", registry, {}, {}, {})}
    models.update(fit(rows, registry, cfg))
    sensitivity = fit(rows, registry, cfg, equal_clips=True)
    models.update({k + "_equal_clips": v for k, v in sensitivity.items()})
    choices = {"fixed": best, "uniform": None}
    rankings = {}
    for name, model in models.items():
        if name != "uniform":
            rankings[name] = forecast(model)
            choices[name] = rankings[name]["selected"]
    return dict(
        train=population(rows),
        fixed_scores=scores,
        selected=choices,
        rankings=rankings,
        parameters={k: asdict(m) for k, m in models.items()},
    )


def estimate(values: np.ndarray, draws: np.ndarray) -> dict:
    samples = (draws @ values) / len(values)
    return {"mean": float(values.mean()), "ci95": interval(samples)}


def calibration(
    probs: np.ndarray, observed: np.ndarray, mass: np.ndarray, totals: np.ndarray, bins: int
) -> dict:
    labels = np.minimum((probs * bins).astype(int), bins - 1)
    records = []
    ece = 0.0
    for i in range(bins):
        hit = labels == i
        if not hit.any():
            continue
        pred = float(np.average(probs[hit], weights=mass[hit]))
        actual = float(np.average(observed[hit], weights=mass[hit]))
        fraction = float(mass[hit].sum() / mass.sum())
        ece += abs(pred - actual) * fraction
        records.append(
            dict(
                bin=i,
                comparisons=int(hit.sum()),
                votes=int(totals[hit].sum()),
                mass=fraction,
                predicted=pred,
                observed=actual,
            )
        )
    return {"ece": ece, "bins": records}


def evaluate(
    rows: list[Vote], registry: list[str], cfg: dict, predictions: dict[str, dict], part: str
) -> dict:
    """Predictions are keyed by evaluation group, supporting either OOF or a single fit."""
    require(rows, part)
    graphs = edges(rows, registry)
    groups = sorted({r.group for r in rows})
    if set(predictions) != set(groups):
        raise ValueError("Incomplete or extraneous predictions")
    _, draws = group_draws(groups, cfg["seed"], cfg["bootstrap_replicates"])
    prompts = sorted(graphs)
    owner = {r.prompt: r.group for r in rows}
    selected = {p: predictions[owner[p]]["selected"] for p in prompts}
    primary = {p: utility(graphs[p], registry) for p in prompts}
    pooled = {p: utility(graphs[p], registry, True) for p in prompts}
    members = [[p for p in prompts if owner[p] == g] for g in groups]
    selection = {}
    fixed = np.array([float(primary[p][selected[p]["fixed"]]) for p in prompts])

    def values(source: dict, actions: list[str | None]) -> dict[str, float]:
        return {
            p: float(source[p][a]) if a is not None else 0.5
            for p, a in zip(prompts, actions, strict=True)
        }

    for name in selected[prompts[0]]:
        actions = [selected[p][name] for p in prompts]
        credit = values(primary, actions)
        sensitivity = values(pooled, actions)
        group_credit = np.array([mean(credit[p] for p in ps) for ps in members])
        delta = np.array(
            [
                mean(credit[p] - float(primary[p][selected[p]["fixed"]]) for p in ps)
                for ps in members
            ]
        )
        summary = dict(
            utility=estimate(group_credit, draws),
            minus_fixed=estimate(delta, draws),
            prompt_macro=mean(credit.values()),
            vote_pooled_edges=mean(mean(sensitivity[p] for p in ps) for ps in members),
            group_utility=group_credit.tolist(),
            group_delta=delta.tolist(),
            leave_one_out_delta=((delta.sum() - delta) / (len(groups) - 1)).tolist()
            if len(groups) > 1
            else [],
        )
        if name != "uniform":
            changed = [x != selected[p]["fixed"] for p, x in zip(prompts, actions, strict=True)]
            diffs = (np.array(list(credit.values())) - fixed)[changed]
            summary.update(
                switches=len(diffs),
                gains=int((diffs > 0).sum()),
                losses=int((diffs < 0).sum()),
                neutral=int((diffs == 0).sum()),
            )
        selection[name] = summary

    # Exactly one unit per group, allocated across prompts, edges and clip comparisons.
    multiplicity = Counter((r.prompt, r.pair) for r in rows)
    mass = np.array([1 / multiplicity[r.prompt, r.pair] / len(graphs[r.prompt]) for r in rows])
    prompt_weights = weights(prompts, [owner[p] for p in prompts], "group")
    by_prompt = dict(zip(prompts, prompt_weights, strict=True))
    mass *= np.array([by_prompt[r.prompt] for r in rows])
    totals = np.array([r.total for r in rows])
    observed = np.array([r.wins / r.total for r in rows])
    group_index = np.array([groups.index(r.group) for r in rows])
    if not np.allclose(np.bincount(group_index, weights=mass), 1):
        raise ValueError("Unequal group weights")
    probability = {}
    statistics = {}
    for name in predictions[groups[0]]["parameters"]:
        models = {g: Model(**predictions[g]["parameters"][name]) for g in groups}
        probs = np.array([models[r.group].predict(r.a, r.b)[0][0] for r in rows])
        metrics = np.array([losses(r, q) for r, q in zip(rows, probs, strict=True)])
        # Descriptive predictive dispersion. No independence assumption or chi-square test.
        residual_sq = totals * (observed - probs) ** 2 / (probs * (1 - probs))
        entry = {
            "mean_squared_pearson_residual": float(np.average(residual_sq, weights=mass)),
            "calibration": calibration(probs, observed, mass, totals, cfg["calibration_bins"]),
        }
        for key, values_array in zip(("log_loss", "brier"), metrics.T, strict=True):
            stats = np.bincount(group_index, weights=mass * values_array)
            statistics[name, key] = stats
            entry[key] = estimate(stats, draws) | dict(
                clip_macro=float(values_array.mean()),
                vote_micro=float(np.average(values_array, weights=totals)),
            )
        probability[name] = entry
    for (name, key), stats in statistics.items():
        probability[name][key]["minus_head_to_head"] = estimate(
            stats - statistics["head_to_head", key], draws
        )
    return dict(
        population=population(rows),
        groups=groups,
        group_prompts=list(map(len, members)),
        selection=selection,
        probability=probability,
    )


def run(train: list[Vote], validation: list[Vote], registry: list[str], cfg: dict) -> dict:
    require(train, "train")
    require(validation, "validation")
    for field in ("group", "prompt"):
        if {getattr(r, field) for r in train} & {getattr(r, field) for r in validation}:
            raise ValueError("Development overlap")
    if {c for r in train for c in (r.clip_a, r.clip_b)} & {
        c for r in validation for c in (r.clip_a, r.clip_b)
    }:
        raise ValueError("Clip overlap")
    edges(train, registry)
    edges(validation, registry)
    membership = folds(train, cfg)
    oof = {}
    folds_run = []
    for i in range(cfg["folds"]):
        fitted = train_policies([r for r in train if membership[r.group] != i], registry, cfg)
        held = [r for r in train if membership[r.group] == i]
        folds_run.append({"fit": fitted, "held": population(held)})
        for g in {r.group for r in held}:
            oof[g] = fitted
    cv = evaluate(train, registry, cfg, oof, "train")
    final = train_policies(train, registry, cfg)
    by_group = {r.group: final for r in validation}
    return dict(
        registry=registry,
        folds=membership,
        cv_fits=folds_run,
        final_fit=final,
        cv=cv,
        validation=evaluate(validation, registry, cfg, by_group, "validation"),
    )
