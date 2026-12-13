"""Validation-only evaluation and paired whole-group percentile intervals."""

from collections.abc import Sequence
from itertools import combinations

import numpy as np

from framebench.baselines import Model, decision, weights
from framebench.development import CLASSES, Edge, complete_slates, enforce_partition, membership


def group_draws(
    groups: Sequence[str], seed: int, replicates: int
) -> tuple[np.ndarray, np.ndarray]:
    """Columns of the multiplicity matrix correspond to sorted eligible group IDs."""
    ids, index = np.unique(groups, return_inverse=True)
    samples = np.random.default_rng(seed).integers(len(ids), size=(replicates, len(ids)))
    counts = np.zeros((replicates, len(ids)), dtype=int)
    np.add.at(counts, (np.arange(replicates)[:, None], samples), 1)
    return index, counts


def group_totals(values: np.ndarray, index: np.ndarray) -> np.ndarray:
    out = np.zeros((int(index.max()) + 1, values.shape[1]))
    np.add.at(out, index, values)
    return out


def interval(values: np.ndarray) -> list[float]:
    return np.quantile(values, [0.025, 0.975]).tolist()


def row_statistics(
    y: np.ndarray, probs: np.ndarray, labels: np.ndarray, uniform: bool
) -> np.ndarray:
    n, k = probs.shape
    if np.any(probs < 0) or not np.allclose(probs.sum(axis=1), 1.0, rtol=0.0, atol=1e-12):
        raise ValueError("invalid predicted class probabilities")
    eye = np.eye(k)
    truth = eye[y]
    loss = -np.log(probs[np.arange(n), y])
    if not np.isfinite(loss).all():
        raise ValueError("nonfinite log loss")
    brier = (probs[:, 0] - truth[:, 0]) ** 2 if k == 2 else np.sum((probs - truth) ** 2, axis=1)
    pred = np.full_like(probs, 0.5) if uniform else eye[labels]
    confusion = truth[:, :, None] * pred[:, None, :]
    correct = pred[np.arange(n), y].copy()
    if k == 2:
        correct[probs[:, 0] == probs[:, 1]] = 0.5
    return np.column_stack((np.ones(n), loss, brier, correct, confusion.reshape(n, k * k)))


def metrics(totals: np.ndarray, k: int) -> dict[str, np.ndarray]:
    v = np.atleast_2d(totals)
    norm = v[:, 0]
    cm = v[:, 4:].reshape(-1, k, k)
    diag = np.diagonal(cm, axis1=1, axis2=2)
    actual, pred = cm.sum(axis=2), cm.sum(axis=1)

    def divide(num: np.ndarray, den: np.ndarray) -> np.ndarray:
        return np.divide(num, den, out=np.zeros_like(num), where=den != 0)

    f1 = divide(2 * diag, actual + pred)
    result = {
        "log_loss": v[:, 1] / norm,
        "brier": v[:, 2] / norm,
        "accuracy": v[:, 3] / norm,
        "macro_f1": f1.mean(axis=1),
    }
    if k == 3:
        result.update(
            tie_precision=divide(diag[:, 2], pred[:, 2]),
            tie_recall=divide(diag[:, 2], actual[:, 2]),
            tie_f1=f1[:, 2],
        )
    return result


def reliability(y: np.ndarray, p: np.ndarray, mass: np.ndarray, bins: int) -> list[dict]:
    index = np.minimum((p * bins).astype(int), bins - 1)
    rows = []
    for i in range(bins):
        hit = index == i
        rows.append(
            {
                "low": i / bins,
                "high": (i + 1) / bins,
                "count": int(hit.sum()),
                "mass": float(mass[hit].sum() / mass.sum()),
                "confidence": float(np.average(p[hit], weights=mass[hit])) if hit.any() else None,
                "observed": float(np.average(y[hit] == 0, weights=mass[hit]))
                if hit.any()
                else None,
            }
        )
    return rows


def evaluate_pairs(
    validation: Sequence[Edge],
    models: dict[str, Model],
    k: int,
    cfg: dict,
    predictions: dict[str, dict],
) -> dict:
    enforce_partition(validation, "validation")
    cases = [e for e in validation if e.label in CLASSES[:k]]
    y = np.array([CLASSES.index(e.label) for e in cases])
    prompts = [e.prompt for e in cases]
    groups = [e.group for e in cases]
    idx, draws = group_draws(groups, cfg["bootstrap_seed"], cfg["bootstrap_replicates"])
    pairs = sorted({(e.a, e.b) for e in cases})
    masses = {mode: weights(prompts, groups, mode) for mode in cfg["evaluation_weights"]}
    results = {}
    boot = {}
    for name, model in models.items():
        p = []
        codes = []
        for e in cases:
            proba, source = model.predict(e.a, e.b)
            label = decision(e.a, e.b, proba)
            predictions[e.comparison]["predictions"][name] = {
                "probabilities": proba,
                "source": source,
                "class": None if name == "uniform" else label,
            }
            p.append(proba)
            codes.append(CLASSES.index(label))
        prob = np.array(p)
        stats = row_statistics(y, prob, np.array(codes), name == "uniform")
        views = {}
        for mode, mass in masses.items():
            sufficient = group_totals(stats * mass[:, None], idx)
            point = metrics(sufficient.sum(axis=0), k)
            resampled = metrics(draws @ sufficient, k)
            views[mode] = {
                metric: {"estimate": float(value[0]), "ci95": interval(resampled[metric])}
                for metric, value in point.items()
            }
            if mode == "prompt":
                boot[name] = resampled
        primary = masses["prompt"]
        cm = stats[:, 4:]
        record = {
            "views": views,
            "confusion_rows": cm.sum(axis=0).reshape(k, k).tolist(),
            "confusion_prompt_mass": ((primary @ cm) / primary.sum()).reshape(k, k).tolist(),
            "pair_metrics": [],
        }
        if k == 2:
            record["reliability"] = reliability(y, prob[:, 0], primary, cfg["reliability_bins"])
        for a, b in pairs:
            mask = np.array([e.a == a and e.b == b for e in cases])
            # Conditional on this matchup under the primary endpoint distribution.
            local = metrics(primary[mask] @ stats[mask], k)
            record["pair_metrics"].append(
                {
                    "a": a,
                    "b": b,
                    "rows": int(mask.sum()),
                    "groups": len({g for g, ok in zip(groups, mask, strict=True) if ok}),
                    "class_counts": np.bincount(y[mask], minlength=k).tolist(),
                    **{m: float(v[0]) for m, v in local.items()},
                }
            )
        results[name] = record
    differences = []
    for first, second in combinations(models, 2):
        for metric in ("log_loss", "accuracy", "brier", "macro_f1"):
            difference = boot[first][metric] - boot[second][metric]
            point = (
                results[first]["views"]["prompt"][metric]["estimate"]
                - results[second]["views"]["prompt"][metric]["estimate"]
            )
            differences.append(
                {
                    "first": first,
                    "second": second,
                    "metric": metric,
                    "estimate": point,
                    "ci95": interval(difference),
                }
            )
    return {
        "coverage": membership(cases),
        "classes": CLASSES[:k],
        "models": results,
        "paired_differences": differences,
        "bootstrap_groups": sorted(set(groups)),
    }


def evaluate_slates(
    validation: Sequence[Edge], registry: list[str], fixed: dict, cfg: dict
) -> dict:
    enforce_partition(validation, "validation")
    slates = complete_slates(validation, registry)
    if not slates:
        raise ValueError("no complete validation slates")
    pids = sorted(slates)
    owner = {e.prompt: e.group for e in validation}
    groups = [owner[p] for p in pids]
    idx, draws = group_draws(groups, cfg["bootstrap_seed"], cfg["bootstrap_replicates"])
    values = {k: np.array([slates[p][g] for p in pids]) for k, g in fixed["selections"].items()}
    values["uniform"] = np.array([np.mean(list(slates[p].values())) for p in pids])
    values["retrospective_max"] = np.array([max(slates[p].values()) for p in pids])
    values["headroom"] = values["retrospective_max"] - values["training_utility"]
    output = {}
    for mode in cfg["evaluation_weights"]:
        w = weights(pids, groups, mode)
        output[mode] = {}
        for name, x in values.items():
            sums = group_totals(np.column_stack((w, w * x)), idx)
            replicate = draws @ sums
            output[mode][name] = {
                "estimate": float(np.average(x, weights=w)),
                "ci95": interval(replicate[:, 1] / replicate[:, 0]),
            }
    return {
        "validation_prompts": len(slates),
        "validation_groups": len(set(groups)),
        "selections": fixed["selections"],
        "views": output,
        "bootstrap_groups": sorted(set(groups)),
        "observations": {p: {"group": owner[p], "utility": slates[p]} for p in pids},
    }
