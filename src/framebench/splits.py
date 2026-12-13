"""Construct and independently check outcome-blind frozen assignments."""

import hashlib
import random
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from itertools import combinations

from framebench.dataset import Dataset, json_bytes, normalize

PARTS = ("train", "validation", "test")
FRACTIONS = (0.70, 0.15, 0.15)


def partition(groups: Mapping[str, str], seed: int) -> dict[str, str]:
    sizes = Counter(groups.values())
    if len(sizes) < len(PARTS):
        raise ValueError("fewer than three independent components")
    order = sorted(sizes)
    random.Random(seed).shuffle(order)
    order.sort(key=sizes.__getitem__, reverse=True)
    prompts = [0, 0, 0]
    counts = [0, 0, 0]
    parts = {}
    for g in order:
        n = sizes[g]

        # Marginal increase in squared load, relative to prompt and group targets.
        def load(i: int, n: int = n) -> float:
            return (
                (2 * prompts[i] * n + n * n) / len(groups) ** 2
                + (2 * counts[i] + 1) / len(sizes) ** 2
            ) / FRACTIONS[i]

        empty = [i for i, c in enumerate(counts) if not c]
        choices = empty if len(sizes) - sum(counts) == len(empty) else range(3)
        i = min(choices, key=load)
        parts[g] = PARTS[i]
        prompts[i] += n
        counts[i] += 1
    return {p: parts[g] for p, g in sorted(groups.items())}


def verify_disjoint(records: Sequence[dict[str, str]]) -> dict[str, int]:
    """Check actual row identities, independently of how assignments were generated."""
    fields = ("prompt", "normalized_prompt", "group", "clip", "comparison")
    seen = {k: defaultdict(set) for k in fields}
    for record in records:
        part = record["partition"]
        if part not in PARTS:
            raise ValueError(f"invalid partition {part}")
        for k in fields:
            seen[k][part].add(record[k])
    overlaps = {
        k: sum(len(s[a] & s[b]) for a, b in combinations(PARTS, 2)) for k, s in seen.items()
    }
    if any(overlaps.values()):
        raise ValueError(f"cross-partition leakage {overlaps}")
    return overlaps


def verify_assignments(
    ds: Dataset, groups: Mapping[str, str], assignment: Mapping[str, str]
) -> dict:
    if set(assignment) != set(ds.prompts) or set(groups) != set(ds.prompts):
        raise ValueError("incomplete or extraneous prompt assignment")
    if set(assignment.values()) != set(PARTS):
        raise ValueError("empty or unknown partition")
    records = []
    by_part: dict[str, list] = defaultdict(list)
    for row in ds.rows:
        p = row.prompt_id
        part = assignment[p]
        by_part[part].append(row)
        for c in (row.left, row.right):
            records.append(
                {
                    "partition": part,
                    "prompt": ds.prompts[p],
                    "normalized_prompt": normalize(ds.prompts[p]),
                    "group": groups[p],
                    "clip": c.id,
                    "comparison": row.comparison,
                }
            )
    overlap = verify_disjoint(records)
    coverage = {}
    for part in PARTS:
        rows = by_part[part]
        pids = {r.prompt_id for r in rows}
        model_pairs = Counter(
            (r.left.model, r.right.model) for r in rows if r.left.model != r.right.model
        )
        coverage[part] = {
            "rows": len(rows),
            "prompts": len(pids),
            "groups": len({groups[p] for p in pids}),
            "clips": len({c.id for r in rows for c in (r.left, r.right)}),
            "models": sorted({c.model for r in rows for c in (r.left, r.right)}),
            "model_pair_rows": {"|".join(k): v for k, v in sorted(model_pairs.items())},
        }
    return {"overlap": overlap, "coverage": coverage}


def split_manifest(ds: Dataset, groups: Mapping[str, str], config: dict, rule_hash: str) -> dict:
    assignment = partition(groups, config["seed"])
    manifest = {
        "version": 1,
        "dataset": config["dataset"],
        "seed": config["seed"],
        "fractions": dict(zip(PARTS, FRACTIONS, strict=True)),
        "algorithm": "largest-first-v1",
        "grouping": config["grouping"],
        "grouping_code_sha256": rule_hash,
        "prompts": {p: {"group": groups[p], "partition": assignment[p]} for p in sorted(groups)},
        **verify_assignments(ds, groups, assignment),
    }
    manifest["split_sha256"] = hashlib.sha256(json_bytes(manifest)).hexdigest()
    return manifest
