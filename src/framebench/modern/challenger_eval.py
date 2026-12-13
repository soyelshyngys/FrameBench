"""Paired Datapoint diagnostics for previously locked prompt-level decisions."""

from collections import Counter, defaultdict
from itertools import combinations

import numpy as np

from framebench.baseline_evaluation import group_draws
from framebench.modern.challengers import KINDS
from framebench.modern.datapoint_metrics import check_members, hindsight
from framebench.modern.lexical_eval import assess, paired
from framebench.modern.preferences import Vote, edges


def relations(pred: dict, owner: dict, vectors: dict) -> dict:
    records = defaultdict(list)
    for a, b in combinations(sorted(pred), 2):
        relation = "same" if owner[a] == owner[b] else "different"
        x, y = pred[a]["semantic"], pred[b]["semantic"]
        u, v = vectors[a], vectors[b]
        cos = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))
        records[relation].append(
            [cos, np.mean(abs(np.subtract(x["q"], y["q"]))), x["selected"] != y["selected"]]
        )
    return {
        k: dict(
            pairs=len(v),
            cosine=float(np.mean(v, axis=0)[0]),
            mean_abs_dq=float(np.mean(v, axis=0)[1]),
            different_choices=int(np.sum(v, axis=0)[2]),
        )
        for k, v in records.items()
    }


def diagnostics(
    rows: list[Vote], reg: list[str], pred: dict, share: np.ndarray, mass: np.ndarray, cfg: dict
) -> dict:
    """Preserve complete prompt slates while varying the judge weights inside each edge."""
    if share.shape != (len(rows),) or np.any((share < 0) | (share > 1)) or np.any(mass <= 0):
        raise ValueError("Invalid ballot weights")
    positions = {pair: i for i, pair in enumerate(combinations(reg, 2))}
    col = np.array([positions[r.pair] for r in rows])
    group, draws = group_draws([r.group for r in rows], cfg["seed"], cfg["bootstrap_replicates"])
    sizes = np.bincount(group)

    def grouped(values: np.ndarray) -> np.ndarray:
        return np.bincount(group, weights=values) / sizes

    def choice(name: str) -> np.ndarray:
        if name == "uniform":
            return np.full(len(sizes), 0.5)
        picks = [pred[r.prompt][name]["selected"] for r in rows]
        values = np.array(
            [
                y if m == r.a else 1 - y if m == r.b else 0
                for m, r, y in zip(picks, rows, share, strict=True)
            ]
        )
        return grouped(values) * (len(reg) / 2)

    fixed = choice("fixed")
    result = {}
    for name in sorted(next(iter(pred.values()))):
        values = choice(name)
        entry = dict(utility=paired(values, draws), minus_fixed=paired(values - fixed, draws))
        if name != "fixed":
            q = np.array([pred[r.prompt][name]["q"][j] for r, j in zip(rows, col, strict=True)])
            for key, v in dict(
                log_loss=-share * np.log(q) - (1 - share) * np.log1p(-q),
                brier=share * (1 - q) ** 2 + (1 - share) * q**2,
                accuracy=np.where(q > 0.5, share, np.where(q < 0.5, 1 - share, 0.5)),
            ).items():
                entry[key] = paired(grouped(v), draws) | dict(
                    pooled=float(np.average(v, weights=mass))
                )
        result[name] = entry
    return result


def gate(kind: str, cv: dict, result: dict, cfg: dict) -> dict:
    trial = cv["results"][kind]
    oof = trial["scores"][str(trial["selected"])]["contrasts"]
    identity = kind + "_identity"
    contrasts = result["contrasts"][kind]
    fixed = contrasts["fixed"]
    balanced = result["balanced"][kind]["minus_fixed"]["mean"]
    return dict(
        nominated=cv["nominee"] == kind,
        oof_positive=all(
            oof[n]["mean"] > 0 for n in ("fixed", "bradley_terry", "head_to_head", identity)
        ),
        validation_positive=all(
            contrasts[n]["mean"] > 0
            for n in (
                "fixed",
                "bradley_terry",
                "head_to_head",
                "lexical_identity",
                "semantic_identity",
            )
        ),
        practical=fixed["mean"] >= cfg["min_gain"],
        intervals=all(contrasts[n]["ci95"][0] > 0 for n in ("fixed", identity)),
        omissions=all(min(contrasts[n]["leave_one_out"]) > 0 for n in ("fixed", identity)),
        judge_stable=balanced > 0
        and balanced > result["balanced"][identity]["minus_fixed"]["mean"],
        switches=fixed["gains"] > fixed["losses"] and result["benefiting_groups"][kind] >= 2,
        varies=len(result["selection"][kind]["choices"]) >= 2,
        above_zero=contrasts[kind + "_zero"]["mean"] > 0,
        above_constants=all(
            result["selection"][kind]["utility"]["mean"] > v
            for v in result["observed_constants"].values()
        ),
    )


def evaluate(
    val: list[Vote],
    split: dict,
    cfg: dict,
    pred: dict,
    weighted: np.ndarray,
    cv: dict,
    vectors: dict,
    baseline: dict,
) -> dict:
    check_members(val, split, "validation")
    reg = split["primary"]
    owner = {r.prompt: r.group for r in val}
    if (
        owner.keys() != pred.keys()
        or owner.keys() != vectors.keys()
        or len(edges(val, reg)) * len(reg) * (len(reg) - 1) != 2 * len(val)
    ):
        raise ValueError("Unexpected complete-slate projection")
    views = {
        kind: assess(val, reg, cfg, pred, "validation", kind, kind + "_identity") for kind in KINDS
    }
    result = views["lexical"].copy()
    result["contrasts"] = {k: v["contrasts"] for k, v in views.items()}
    result["benefiting_groups"] = {
        k: len({owner[p] for p, d in v["fixed"]["changed"].items() if d > 0})
        for k, v in result["contrasts"].items()
    }
    result["hindsight"] = hindsight(val, reg, cfg, result["selection"])
    gap = result["hindsight"]["minus"]["fixed"]["mean"]
    result["fraction_closed"] = {
        k: v["fixed"]["mean"] / gap if gap > 0 else None for k, v in result["contrasts"].items()
    }
    result["observed_constants"] = {
        m: baseline["generators"][m]["utility"]["mean"] for m in cfg["constants"]
    }
    result["relations"] = relations(pred, owner, vectors)
    raw = diagnostics(
        val, reg, pred, np.array([r.wins / r.total for r in val]), np.ones(len(val)), cfg
    )
    for name, stats in raw.items():
        selection = result["selection"][name]
        np.testing.assert_allclose(
            stats["utility"]["groups"], selection["group_utility"], rtol=0, atol=1e-12
        )
        selection["leave_one_out"] = stats["utility"]["leave_one_out"]
        if name == "fixed":
            continue
        for key in ("log_loss", "brier"):
            metric = result["probability"][name][key]
            np.testing.assert_allclose(metric["mean"], stats[key]["mean"], atol=1e-12, rtol=0)
            metric["groups"] = stats[key]["groups"]
        result["probability"][name]["accuracy"] = stats["accuracy"]
    _, draws = group_draws(result["groups"], cfg["seed"], cfg["bootstrap_replicates"])
    result["probability_contrasts"] = {
        k: {
            n: {
                metric: paired(
                    np.subtract(raw[k][metric]["groups"], raw[n][metric]["groups"]), draws
                )
                for metric in ("log_loss", "brier", "accuracy")
            }
            for n in raw
            if n not in ("fixed", k)
        }
        for k in KINDS
    }
    result["balanced"] = diagnostics(val, reg, pred, weighted[:, 0], weighted[:, 1], cfg)
    for name in ("uniform", "fixed", "head_to_head", "bradley_terry"):
        np.testing.assert_allclose(
            result["balanced"][name]["utility"]["groups"],
            baseline["balanced_judges"]["selection"][name]["groups"],
            atol=1e-12,
            rtol=0,
        )
    categories = defaultdict(list)
    for r in val:
        categories[split["assignments"][r.prompt]["category"]].append(r)
    result["categories"] = {}
    for label, rows in categories.items():
        sub = {r.prompt: pred[r.prompt] for r in rows}
        record = assess(rows, reg, cfg, sub, "validation", "semantic", "semantic_identity")
        result["categories"][label] = dict(
            population=record["population"],
            selection=record["selection"],
            switches={
                k: dict(
                    Counter(
                        "gain" if d > 0 else "loss" if d < 0 else "neutral"
                        for p, d in result["contrasts"][k]["fixed"]["changed"].items()
                        if p in sub
                    )
                )
                for k in KINDS
            },
        )
    result["gate"] = {k: gate(k, cv, result, cfg) for k in KINDS}
    result["candidate"] = next((k for k, v in result["gate"].items() if all(v.values())), None)
    return result
