"""Join sealed predictions to Phase 2 consensus and compute the two locked endpoints."""

import gzip
import json
from collections import Counter
from itertools import combinations
from math import fsum
from pathlib import Path

import numpy as np

from framebench.baseline_evaluation import group_draws
from framebench.dataset import checksum, identifier, json_bytes
from framebench.development import (
    CLASSES,
    Edge,
    complete_slates,
    membership,
    population,
    scoped_lines,
)
from framebench.readout.frozen import (
    CHECK,
    INPUTS,
    LINEAGE,
    B,
    Frozen,
    file_json,
    open_frozen_grid,
    persist,
    predict,
    prompt_view,
)
from framebench.routing_evaluation import estimates, summarize
from framebench.routing_study import METRICS, masses, stats


def project(root: Path, f: Frozen, part: str) -> list[Edge]:
    owners = f.owners(part)
    if part == "test":
        open_frozen_grid(root, f)  # Fail before opening any outcome-bearing file.
    lineage = root / LINEAGE
    for name in ("rows.jsonl", "clips.json", "consensus.jsonl"):
        if checksum(lineage / name) != f.inventory["lineage_sha256"][name]:
            raise ValueError(f"changed frozen outcome lineage: {name}")
    clips = file_json(lineage / "clips.json")
    rows = {r["row_id"]: r for r in scoped_lines(lineage / "rows.jsonl", set(owners))}
    edges = []
    consumed = set()
    for consensus in scoped_lines(lineage / "consensus.jsonl", set(owners)):
        p, c = consensus["prompt_id"], consensus["comparison_id"]
        annotations = []
        pairs = set()
        for rid in consensus["rows"]:
            r = rows[rid]
            left, right = r["left_clip"], r["right_clip"]
            if (
                r["prompt_id"] != p
                or r["comparison_id"] != c
                or rid in consumed
                or identifier("pair", *sorted((left, right))) != c
            ):
                raise ValueError("invalid clip/comparison lineage")
            annotations.append((rid, r["labels"]["Overall"]))
            pairs.add((clips[left]["model"], clips[right]["model"]))
            consumed.add(rid)
        label = consensus["labels"]["Overall"]
        votes = {v for _, v in annotations if v}
        if label != (None if len(votes) > 1 else next(iter(votes), "")) or len(pairs) != 1:
            raise ValueError("inconsistent Overall consensus or generator identity")
        a, b = pairs.pop()
        if a >= b or consensus["same_model"] or label not in (*CLASSES, None, ""):
            raise ValueError("unexpected release comparison")
        edges.append(Edge(part, p, owners[p], c, a, b, label, tuple(annotations)))
    counts = population(edges)
    if consumed != rows.keys() or any(
        counts[k] != f.split["coverage"][part][k] for k in ("rows", "prompts", "groups")
    ):
        raise ValueError("incomplete outcome projection")
    return sorted(edges, key=lambda e: e.comparison)


def align(
    grid: dict, edges: list[Edge], owners: dict[str, str], part: str
) -> tuple[list[Edge], dict]:
    registry = grid["registry"]
    pairs = list(combinations(registry, 2))
    if (
        grid["partition"] != part
        or grid["prompts"].keys() != owners.keys()
        or [tuple(pair) for pair in grid["pairs"]] != pairs
        or any(row["group"] != owners[p] for p, row in grid["prompts"].items())
    ):
        raise ValueError("prediction grid membership or orientation mismatch")
    index = {pair: i for i, pair in enumerate(pairs)}
    seen = set()
    cases = []
    for e in edges:
        if (
            e.partition != part
            or e.group != owners.get(e.prompt)
            or (e.a, e.b) not in index
            or e.comparison in seen
            or e.label not in (*CLASSES, None, "")
        ):
            raise ValueError("unmatched or duplicate comparison")
        seen.add(e.comparison)
        if e.label in ("A", "B"):
            cases.append(e)
    models = ("lexical", "identity", "zero_text", "head_to_head", "bradley_terry")
    probs = {
        name: np.array([grid["prompts"][e.prompt]["p_a"][name][index[e.a, e.b]] for e in cases])
        for name in models
    }
    return cases, probs


def pairwise(cases: list[Edge], probs: dict, cfg: dict) -> dict:
    idx, draws = group_draws(
        [e.group for e in cases], cfg["bootstrap_seed"], cfg["bootstrap_replicates"]
    )
    values = {m: stats(cases, v) for m, v in probs.items()}
    views, diffs = {}, {}
    for mode in ("group", "prompt", "row"):
        w = masses(cases, mode)
        summaries = {m: summarize(v, w, idx, draws) for m, v in values.items()}
        views[mode] = {m: estimates(*s, METRICS) for m, s in summaries.items()}
        point, boot = summaries["lexical"]
        diffs[mode] = {
            m: estimates(point - p, boot - b, METRICS)
            for m, (p, b) in summaries.items()
            if m != "lexical"
        }
    primary = diffs["group"]["head_to_head"]["accuracy"]
    lower, upper = primary["ci95"]
    met = primary["estimate"] >= cfg["primary_target"]
    return {
        "coverage": membership(cases),
        "views": views,
        "lexical_minus": diffs,
        "primary_decision": {
            "point_meets_target": met,
            "interval_excludes_zero": lower > 0 or upper < 0,
            "lower_above_zero": lower > 0,
            "lower_reaches_target": lower >= cfg["primary_target"],
            "success": met and lower > 0,
        },
    }


def influence(deltas: np.ndarray, groups: list[str]) -> dict:
    # Express signed changes in half-win units to avoid floating-point sign artifacts.
    # Derive the actual utility totals from the supplied values with stable summation.
    group_values = {
        g: [float(d) for d, h in zip(deltas, groups, strict=True) if h == g]
        for g in sorted(set(groups))
    }

    sums = {g: fsum(v) for g, v in group_values.items()}
    omitted = {
        g: fsum(v for h, x in group_values.items() if h != g for v in x)
        / (len(groups) - len(group_values[g]))
        for g in sums
        if len(group_values[g]) < len(groups)
    }
    out = {}
    for label, sign in (("positive", 1), ("negative", -1)):
        side = {g: sign * s for g, s in sums.items() if sign * s > 0}
        total = fsum(side.values())
        key = min(side, key=lambda g: (-side[g], g)) if side else None
        out[label] = {
            "groups": len(side),
            "magnitude": total,
            "largest_group": key,
            "largest_share": side[key] / total if key else None,
        }
    signs = {int(np.sign(x)) for x in omitted.values()}
    return {
        "group_sums": sums,
        "leave_one_out": omitted,
        "range": [min(omitted.values()), max(omitted.values())] if omitted else None,
        "sign_changes": any(s != int(np.sign(fsum(deltas))) for s in signs),
        "concentration": out,
    }


def selection(edges: list[Edge], grid: dict, cfg: dict) -> dict:
    slates = complete_slates(edges, grid["registry"])
    if not slates:
        return {"coverage": {"comparisons": 0, "prompts": 0, "groups": 0}, "estimable": False}
    names = ["lexical", "fixed", "identity", "zero_text", "retrospective_max"]
    pids = sorted(slates)
    groups = [grid["prompts"][p]["group"] for p in pids]
    idx, draws = group_draws(groups, cfg["bootstrap_seed"], cfg["bootstrap_replicates"])
    policies = {n: [grid["prompts"][p]["selected"][n] for p in pids] for n in names[:-1]}
    v = np.array(
        [
            [*(slates[p][policies[n][i]] for n in names[:-1]), max(slates[p].values())]
            for i, p in enumerate(pids)
        ]
    )
    point, boot = summarize(v, np.ones(len(pids)), idx, draws)
    # All credits are multiples of 1/(2*(K-1)); recover their exact integer difference.
    scale = 2 * (len(grid["registry"]) - 1)
    ticks = np.rint(v[:, 0] * scale).astype(int) - np.rint(v[:, 1] * scale).astype(int)
    changes = [
        {
            "prompt": p,
            "group": groups[i],
            "selected": policies["lexical"][i],
            "delta": ticks[i] / scale,
        }
        for i, p in enumerate(pids)
        if policies["lexical"][i] != policies["fixed"][i]
    ]
    inf = influence(ticks, groups)
    inf["group_sums"] = {g: s / scale for g, s in inf["group_sums"].items()}
    inf["leave_one_out"] = {g: v / scale for g, v in inf["leave_one_out"].items()}
    inf["range"] = [v / scale for v in inf["range"]] if inf["range"] else None
    for side in inf["concentration"].values():
        side["magnitude"] /= scale
    return {
        "estimable": True,
        "coverage": {
            "comparisons": len(pids) * len(grid["pairs"]),
            "prompts": len(pids),
            "groups": len(set(groups)),
        },
        "utilities": estimates(point, boot, names),
        "lexical_minus": estimates(point[0] - point[1:], boot[:, [0]] - boot[:, 1:], names[1:]),
        "counts": {m: dict(Counter(arms)) for m, arms in policies.items()},
        "switches": changes,
        "changed_groups": len({r["group"] for r in changes}),
        "switch_counts": {
            key: sum(int(np.sign(r["delta"])) == s for r in changes)
            for key, s in (("gains", 1), ("losses", -1), ("neutral", 0))
        },
        "influence": inf,
        "observations": {
            p: {"group": groups[i], "utility": slates[p]} for i, p in enumerate(pids)
        },
    }


def evaluate(grid: dict, edges: list[Edge], owners: dict, part: str, cfg: dict) -> dict:
    cases, probs = align(grid, edges, owners, part)
    return {
        "partition": part,
        "inventory": population(edges),
        "pairs": pairwise(cases, probs, cfg),
        "slates": selection(edges, grid, cfg),
    }


def preflight(root: Path, f: Frozen) -> None:
    part = "validation"
    grid = predict(f, prompt_view(root, f, part), part)
    old = file_json(root / B / "validation_selections.json")
    for p, r in old["prompts"].items():
        for name, s in r.items():
            if (
                grid["prompts"][p]["rankings"][name] != s["ranking"]
                or grid["prompts"][p]["scores"][name] != s["scores"]
            ):
                raise ValueError("archived rankings or scores differ")
    edges = project(root, f, part)
    cases, probs = align(grid, edges, f.owners(part), part)
    with gzip.open(root / B / "validation_predictions.jsonl.gz", "rt") as stream:
        saved = [json.loads(line) for line in stream]
    if len(saved) != len(cases):
        raise ValueError("validation eligibility differs")
    for i, (r, e) in enumerate(zip(saved, cases, strict=True)):
        if (r["comparison"], r["prompt"], r["group"], r["a"], r["b"], r["overall"]) != (
            e.comparison,
            e.prompt,
            e.group,
            e.a,
            e.b,
            e.label,
        ):
            raise ValueError("validation join differs")
        if any(r["p_a"][n] != v[i] for n, v in probs.items()):
            raise ValueError("archived probability differs")
    res = evaluate(grid, edges, f.owners(part), part, f.cfg)
    earlier = file_json(root / B / "results.json")
    for name in ("views", "lexical_minus"):
        if res["pairs"][name] != earlier["pairs"][name]:
            raise ValueError("validation pairwise scores/intervals differ")
    for name in ("utilities", "lexical_minus", "counts"):
        if res["slates"][name] != earlier["slates"][name]:
            raise ValueError("validation slate scores/intervals differ")
    persist(root, INPUTS, json_bytes(f.inventory))
    persist(
        root,
        CHECK,
        json_bytes(
            {
                "input_manifest_sha256": grid["input_manifest_sha256"],
                "prediction_rows": len(saved),
                "prompts": len(old["prompts"]),
                "complete_slates": res["slates"]["coverage"],
                "archived_probabilities_scores_rankings_exact": True,
                "paired_intervals_exact": True,
            }
        ),
    )
