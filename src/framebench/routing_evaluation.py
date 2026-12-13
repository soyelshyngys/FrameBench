"""Paired validation evaluation of the single registered lexical challenger."""

import gzip
import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from scipy.special import expit

from framebench.baseline_evaluation import group_draws, group_totals, interval
from framebench.dataset import checksum, json_bytes, save
from framebench.development import Edge, complete_slates, enforce_partition, membership, read_edges
from framebench.lexical import Router
from framebench.routing_study import (
    METRICS,
    PRIOR,
    compressed_lines,
    inputs,
    masses,
    scoped_text,
    stats,
)


def align_saved(edges: Sequence[Edge], rows: Sequence[dict]) -> dict[str, np.ndarray]:
    enforce_partition(edges, "validation")
    if any(r["partition"] != "validation" for r in rows):
        raise ValueError("reference predictions outside validation")
    decisive = [r for r in rows if r["overall"] in ("A", "B")]
    by_id = {r["comparison"]: r for r in decisive}
    if (
        len(decisive) != len(by_id)
        or len(edges) != len(by_id)
        or set(by_id) != {e.comparison for e in edges}
    ):
        raise ValueError("unmatched validation comparison population")
    out = {"head_to_head": [], "bradley_terry": []}
    for e in edges:
        r = by_id[e.comparison]
        if (r["prompt"], r["group"], r["a"], r["b"], r["overall"]) != (
            e.prompt,
            e.group,
            e.a,
            e.b,
            e.label,
        ):
            raise ValueError("reference orientation, membership or outcome mismatch")
        for name, values in out.items():
            values.append(r["predictions"][name]["probabilities"][0])
    return {key: np.asarray(v) for key, v in out.items()}


def summarize(
    values: np.ndarray, w: np.ndarray, idx: np.ndarray, draws: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    totals = group_totals(np.column_stack((w, values * w[:, None])), idx)
    sampled = draws @ totals
    return totals[:, 1:].sum(axis=0) / totals[:, 0].sum(), sampled[:, 1:] / sampled[:, [0]]


def estimates(point: np.ndarray, samples: np.ndarray, names: Sequence[str]) -> dict:
    return {
        name: {"estimate": float(point[i]), "ci95": interval(samples[:, i])}
        for i, name in enumerate(names)
    }


def pair_metrics(edges: list[Edge], probs: dict[str, np.ndarray], cfg: dict) -> dict:
    enforce_partition(edges, "validation")
    groups = [e.group for e in edges]
    idx, draws = group_draws(groups, cfg["bootstrap_seed"], cfg["bootstrap_replicates"])
    observations = {m: stats(edges, p) for m, p in probs.items()}
    views, differences = {}, {}
    for mode in ("group", "prompt", "row"):
        mass = masses(edges, mode)
        summaries = {m: summarize(v, mass, idx, draws) for m, v in observations.items()}
        views[mode] = {m: estimates(*s, METRICS) for m, s in summaries.items()}
        point, rep = summaries["lexical"]
        differences[mode] = {
            m: estimates(point - val, rep - r, METRICS)
            for m, (val, r) in summaries.items()
            if m != "lexical"
        }
    w = masses(edges, "group")
    pairs = {}
    for a, b in sorted({(e.a, e.b) for e in edges}):
        which = [i for i, e in enumerate(edges) if (e.a, e.b) == (a, b)]
        pairs[a + "|" + b] = {
            **membership(edges[i] for i in which),
            "metrics": {
                m: dict(zip(METRICS, np.average(v[which], axis=0, weights=w[which]), strict=True))
                for m, v in observations.items()
            },
        }
    group_stats = {}
    for g in sorted(set(groups)):
        which = [i for i, e in enumerate(edges) if e.group == g]
        accuracies = {
            m: float(np.average(v[which, 2], weights=w[which])) for m, v in observations.items()
        }
        group_stats[g] = {
            **membership(edges[i] for i in which),
            "accuracy": accuracies,
            "delta_h2h": accuracies["lexical"] - accuracies["head_to_head"],
            "delta_identity": accuracies["lexical"] - accuracies["identity"],
        }
    decision_changes = {
        name: int(np.count_nonzero((probs["lexical"] >= 0.5) != (p >= 0.5)))
        for name, p in probs.items()
        if name != "lexical"
    }
    return {
        "coverage": membership(edges),
        "views": views,
        "lexical_minus": differences,
        "groups": group_stats,
        "pairs": pairs,
        "changed_decisions": decision_changes,
    }


def slate_metrics(
    validation: list[Edge], registry: list[str], selections: dict, old: dict, cfg: dict
) -> dict:
    enforce_partition(validation, "validation")
    slates = complete_slates(validation, registry)
    owner = {e.prompt: e.group for e in validation}
    observations = {p: {"utility": u, "group": owner[p]} for p, u in slates.items()}
    if observations != old["observations"] or selections.keys() != owner.keys():
        raise ValueError("slate observations or eligible selection universe differ")
    fixed = old["selections"]["training_utility"]
    pids = sorted(slates)
    gs = [owner[p] for p in pids]
    names = ["lexical", "identity", "zero_text", "fixed", "retrospective_max"]
    idx, draws = group_draws(gs, cfg["bootstrap_seed"], cfg["bootstrap_replicates"])
    policies = {n: [selections[p][n]["ranking"][0] for p in pids] for n in names[:3]}
    policies["fixed"] = [fixed] * len(pids)
    data = np.array(
        [
            [*(slates[p][policies[n][i]] for n in names[:-1]), max(slates[p].values())]
            for i, p in enumerate(pids)
        ]
    )
    point, rep = summarize(data, np.ones(len(pids)), idx, draws)
    for i, k in ((3, "training_utility"), (4, "retrospective_max")):
        np.testing.assert_allclose(
            point[i], old["views"]["prompt"][k]["estimate"], rtol=0, atol=1e-12
        )
    changes = [
        {
            "prompt": p,
            "group": gs[i],
            "selected": policies["lexical"][i],
            "utility": data[i, 0],
            "fixed_utility": data[i, 3],
            "delta": data[i, 0] - data[i, 3],
        }
        for i, p in enumerate(pids)
        if policies["lexical"][i] != fixed
    ]
    return {
        "prompts": len(pids),
        "groups": len(set(gs)),
        "fixed_generator": fixed,
        "utilities": estimates(point, rep, names),
        "lexical_minus": estimates(point[0] - point[1:], rep[:, [0]] - rep[:, 1:], names[1:]),
        "counts": {n: dict(Counter(v)) for n, v in policies.items()},
        "changed": changes,
        "changed_fraction": len(changes) / len(pids),
        "gains": sum(r["delta"] > 0 for r in changes).item() if changes else 0,
        "losses": sum(r["delta"] < 0 for r in changes).item() if changes else 0,
        "neutral": sum(r["delta"] == 0 for r in changes).item() if changes else 0,
    }


def evaluate(root: Path, out: Path) -> None:
    cfg, base, split, fp = inputs(root)
    fit = json.loads(gzip.decompress((out / "fit.json.gz").read_bytes()))
    if (
        fit["fingerprints"] != fp
        or fit["cv_sha256"] != checksum(out / "cv.json")
        or fit["oof_sha256"] != checksum(out / "oof_predictions.jsonl.gz")
    ):
        raise ValueError("fit inputs or OOF artifacts changed")
    models = {k: Router.restore(r["model"]) for k, r in fit["models"].items()}
    registry = models["lexical"].generators
    ids = {p for p, v in split["prompts"].items() if v["partition"] == "validation"}
    texts = scoped_text(root, cfg, split, ids, "validation")
    matrices = {n: m.scores(texts) for n, m in models.items()}
    matrices["zero_text"] = models["lexical"].scores(texts, zero=True)
    predictions = {}
    for i, p in enumerate(sorted(ids)):
        predictions[p] = {
            n: {
                "ranking": [registry[j] for j in np.argsort(-s[i], kind="stable")],
                "scores": s[i].tolist(),
            }
            for n, s in matrices.items()
        }
    save(
        out / "validation_selections.json",
        json_bytes({"partition": "validation", "registry": registry, "prompts": predictions}),
    )
    val = read_edges(root, base, "validation")
    edges = [e for e in val if e.label in ("A", "B")]
    old = json.loads((root / PRIOR / "results.json").read_bytes())
    if membership(edges) != old["binary"]["coverage"]:
        raise ValueError("validation population differs from Phase 3A")
    with gzip.open(root / PRIOR / "validation_predictions.jsonl.gz", "rb") as f:
        probs = align_saved(edges, [json.loads(line) for line in f])
    for n in matrices:
        probs[n] = expit(
            [
                predictions[e.prompt][n]["scores"][registry.index(e.a)]
                - predictions[e.prompt][n]["scores"][registry.index(e.b)]
                for e in edges
            ]
        )
    pairs = pair_metrics(edges, probs, cfg)
    for n in ("head_to_head", "bradley_terry"):
        for w in ("group", "prompt", "row"):
            for k in METRICS:
                observed = pairs["views"][w][n][k]
                expected = old["binary"]["models"][n]["views"][w][k]
                np.testing.assert_allclose(
                    [observed["estimate"], *observed["ci95"]],
                    [expected["estimate"], *expected["ci95"]],
                    atol=1e-12,
                    rtol=0,
                )
    slates = slate_metrics(val, registry, predictions, old["slates"], cfg)
    rows = [
        {
            "partition": "validation",
            "comparison": e.comparison,
            "prompt": e.prompt,
            "group": e.group,
            "a": e.a,
            "b": e.b,
            "overall": e.label,
            "p_a": {n: v[i] for n, v in probs.items()},
        }
        for i, e in enumerate(edges)
    ]
    compressed_lines(out / "validation_predictions.jsonl.gz", rows)
    result = {
        "pairs": pairs,
        "slates": slates,
        "validation_text": models["lexical"].vocabulary.transform(texts)[1],
        "unique_rankings": len({tuple(r["lexical"]["ranking"]) for r in predictions.values()}),
        "rankings_changed_from_zero": sum(
            r["lexical"]["ranking"] != r["zero_text"]["ranking"] for r in predictions.values()
        ),
        "fit_sha256": checksum(out / "fit.json.gz"),
        "selections_sha256": checksum(out / "validation_selections.json"),
    }
    save(out / "results.json", json_bytes(result))
