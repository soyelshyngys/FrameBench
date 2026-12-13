"""Datapoint validation diagnostics. No forecasts are fit in this module."""

from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

from framebench.baseline_evaluation import group_draws
from framebench.dataset import checksum
from framebench.modern.datapoint import query
from framebench.modern.datapoint_export import allowed
from framebench.modern.lexical_eval import assess, paired
from framebench.modern.pilot import estimate
from framebench.modern.preferences import Vote, require


def check_members(rows: list[Vote], split: dict, part: str) -> None:
    require(rows, part)
    if {r.prompt: r.group for r in rows} != allowed(split, part):
        raise ValueError("Unexpected development prompts")


def judge_weights(
    base: Path, manifest: dict, split: dict, train: list[Vote], val: list[Vote]
) -> tuple[dict, np.ndarray]:
    """Reconcile within the approved primary projection, returning no judge identifiers."""
    check_members(train, split, "train")
    check_members(val, split, "validation")
    for kind in ("pairs", "responses"):
        name = f"data/{kind}/train.parquet"
        if checksum(base / name) != manifest["files"][name]["sha256"]:
            raise ValueError("Raw ballot input mismatch")
    # IDs and cohort come only from the pinned split. Both publisher-train tables
    # also contain expanded reserve prompts. Filter both sides before aggregation.
    validation = tuple(sorted(allowed(split, "validation")))
    ids = tuple(sorted(set(validation) | allowed(split, "train").keys()))
    cohort = tuple(split["primary"])
    records = query(
        base,
        f"""
        create temp table approved as
        select p.prompt_id, p.prompt_id in {validation} as val,
               least(p.model_a,p.model_b) as a, greatest(p.model_a,p.model_b) as b,
               r.annotator, (r.chosen='a')=(p.model_a<p.model_b) as win
        from (select * from 'data/pairs/train.parquet' where prompt_id in {ids}
              and model_a in {cohort} and model_b in {cohort}) p
        join (select * from 'data/responses/train.parquet' where prompt_id in {ids}) r
        using (prompt_id,pair_key);
        create temp table workload as
        select annotator, countif(val)::bigint as nv, countif(not val)::bigint as nt
        from approved group by annotator;
        with aggregated as (
          select prompt_id,a,b,count(*) as n,countif(win)::bigint as k,
                 fsum(1.0/nv order by nv) filter(val) as mass,
                 fsum(1.0/nv order by nv) filter(val and win) as credit
          from approved join workload using(annotator) group by prompt_id,a,b
        )
        select *, (select count(*) from workload where nt>0) as training,
                  (select count(*) from workload where nv>0) as validation,
                  (select count(*) from workload where nv>0 and nt>0) as shared,
                  (select sum(nv)::bigint from workload where nt>0) as shared_validation_votes
        from aggregated order by prompt_id,a,b
    """,
    )
    lookup = {(d["prompt_id"], d["a"], d["b"]): d for d in records}
    if len(lookup) != len(train) + len(val):
        raise ValueError("Unexpected development ballot coverage")
    weighted = []
    for row in train + val:
        rec = lookup[row.prompt, row.a, row.b]
        if row.total != rec["n"] or row.wins != rec["k"]:
            raise ValueError("Canonical raw counts disagree")
        if row.partition == "validation":
            weighted.append([(rec["credit"] or 0) / rec["mass"], rec["mass"]])
    summary = {
        k: records[0][k] for k in ("training", "validation", "shared", "shared_validation_votes")
    }
    result = np.array(weighted)
    if not np.isclose(result[:, 1].sum(), summary["validation"], rtol=1e-12):
        raise ValueError("Judge masses do not sum to one per validation judge")
    return summary, result


def diagnostics(
    rows: list[Vote],
    reg: list[str],
    cfg: dict,
    policies: dict,
    share: np.ndarray,
    mass: np.ndarray,
    *,
    detail: bool,
) -> dict:
    """Fractional ballot sensitivity and descriptive breakdowns on a balanced panel."""
    require(rows, "validation")
    pairs = list(combinations(reg, 2))
    index = {pair: i for i, pair in enumerate(pairs)}
    col = np.array([index[r.pair] for r in rows])
    group, draws = group_draws([r.group for r in rows], cfg["seed"], cfg["bootstrap_replicates"])
    sizes = np.bincount(group)
    # One cell per (prompt, unordered pair). Row order need not be rectangular.
    cell = group * len(pairs) + col
    counts = np.bincount(cell, minlength=len(sizes) * len(pairs))
    if np.any(counts == 0) or np.any(
        counts.reshape(-1, len(pairs)) != sizes[:, None] / len(pairs)
    ):
        raise ValueError("Incomplete comparison panel")

    def by_pair(x: np.ndarray) -> np.ndarray:
        return (np.bincount(cell, weights=x) / counts).reshape(-1, len(pairs)).mean(axis=0)

    observed = by_pair(share)
    matchups = [
        dict(a=a, b=b, share_a=float(observed[i]), methods={}) for i, (a, b) in enumerate(pairs)
    ]
    generators = {}
    credit = {}
    for model in reg:
        side = np.array([1 if a == model else -1 if b == model else 0 for a, b in pairs])
        mask = side != 0
        earned = np.where(side[col] > 0, share, 1 - share)
        means = np.bincount(group, weights=earned * mask[col]) / np.bincount(group[mask[col]])
        credit[model] = means
        generators[model] = dict(utility=estimate(means, draws), methods={})
    selection = {}
    probability = {}
    scores = {}
    for name, entry in policies.items():
        model = entry["selected"]
        values = credit[model] if model else np.full(len(sizes), 0.5)
        selection[name] = paired(values, draws)
        if name == "fixed":
            continue
        forecasts = np.array(entry["q"])
        q = forecasts[col]
        metrics = {
            "log_loss": -share * np.log(q) - (1 - share) * np.log1p(-q),
            "brier": share * (1 - q) ** 2 + (1 - share) * q**2,
            "choice_accuracy": np.where(q > 0.5, share, np.where(q < 0.5, 1 - share, 0.5)),
        }
        probability[name] = {}
        for metric, v in metrics.items():
            scores[name, metric] = np.bincount(group, weights=v) / sizes
            probability[name][metric] = paired(scores[name, metric], draws) | {
                "pooled": float(np.average(v, weights=mass))
            }
        if detail:
            per_pair = {metric: by_pair(v) for metric, v in metrics.items()}
            for i, row in enumerate(matchups):
                row["methods"][name] = dict(
                    q=float(forecasts[i]), **{k: float(v[i]) for k, v in per_pair.items()}
                )
            for model in reg:
                mask = np.array([model in pair for pair in pairs])
                generators[model]["methods"][name] = {
                    k: float(v[mask].mean()) for k, v in per_pair.items()
                }
    for name, entry in probability.items():
        for metric, result in entry.items():
            result["minus_identity"] = paired(
                scores[name, metric] - scores["identity", metric], draws
            )
    result = dict(selection=selection, probability=probability)
    if detail:
        result.update(matchups=matchups, generators=generators)
    return result


def evaluate(
    val: list[Vote], split: dict, cfg: dict, policies: dict, weighted: np.ndarray
) -> dict:
    check_members(val, split, "validation")
    reg = split["primary"]
    predictions = {r.prompt: policies for r in val}
    result = assess(val, reg, cfg, predictions, "validation", challenger="fixed")
    if len(val) != len(predictions) * len(reg) * (len(reg) - 1) // 2 or any(
        r.total != 10 for r in val
    ):
        raise ValueError("Expected complete single-clip Datapoint slates")
    raw = diagnostics(
        val,
        reg,
        cfg,
        policies,
        np.array([r.wins / r.total for r in val]),
        np.array([r.total for r in val]),
        detail=True,
    )
    for name, policy in result["selection"].items():
        values = raw["selection"][name]
        np.testing.assert_allclose(values["groups"], policy["group_utility"], atol=1e-12, rtol=0)
        policy["leave_one_out"] = values["leave_one_out"]
    for name, metrics in result["probability"].items():
        for metric in ("log_loss", "brier"):
            extended = raw["probability"][name][metric]
            np.testing.assert_allclose(
                extended["mean"], metrics[metric]["mean"], atol=1e-12, rtol=0
            )
            metrics[metric].update(
                groups=extended["groups"], leave_one_out=extended["leave_one_out"]
            )
        metrics["choice_accuracy"] = raw["probability"][name]["choice_accuracy"]
    result["matchups"] = raw["matchups"]
    result["generators"] = raw["generators"]
    result["balanced_judges"] = diagnostics(
        val, reg, cfg, policies, weighted[:, 0], weighted[:, 1], detail=False
    )
    result["categories"] = {}
    categories = defaultdict(list)
    for r in val:
        categories[split["assignments"][r.prompt]["category"]].append(r)
    for name, rows in categories.items():
        subset = assess(
            rows, reg, cfg, {r.prompt: policies for r in rows}, "validation", challenger="fixed"
        )
        result["categories"][name] = {
            k: subset[k] for k in ("population", "selection", "probability", "contrasts", "groups")
        }
    result["hindsight"] = hindsight(val, reg, cfg, result["selection"])
    return result


def hindsight(rows: list[Vote], reg: list[str], cfg: dict, selection: dict) -> dict:
    from framebench.modern.preferences import edges, utility

    require(rows, "validation")
    owner = {r.prompt: r.group for r in rows}
    graphs = edges(rows, reg)
    group, draws = group_draws(
        [owner[p] for p in graphs], cfg["seed"], cfg["bootstrap_replicates"]
    )
    maxima = np.array([float(max(utility(graph, reg).values())) for graph in graphs.values()])
    values = np.bincount(group, weights=maxima) / np.bincount(group)
    return dict(
        utility=paired(values, draws),
        prompt_macro=float(maxima.mean()),
        minus={
            n: paired(values - entry["group_utility"], draws) for n, entry in selection.items()
        },
    )
