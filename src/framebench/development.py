"""Verified development-only projection of the immutable Phase 2 consensus."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path

from framebench.dataset import checksum, json_bytes, save

PARTITIONS = ("train", "validation")
CLASSES = ("A", "B", "same")
PROMPT_KEY = re.compile(rb'"prompt_id":"(prompt_[0-9a-f]{24})"')


@dataclass(frozen=True)
class Edge:
    partition: str
    prompt: str
    group: str
    comparison: str
    a: str
    b: str
    label: str | None
    # Canonically oriented (raw row ID, Overall judgment).
    annotations: tuple[tuple[str, str], ...]


def enforce_partition(edges: Sequence[Edge], partition: str) -> None:
    if partition not in PARTITIONS or not edges or any(r.partition != partition for r in edges):
        raise ValueError(f"expected a nonempty, exclusively {partition} development population")


def manifest(root: Path, cfg: dict) -> dict:
    path = root / "experiments/rewardbench-v1/split.json"
    s = json.loads(path.read_bytes())
    declared = s.pop("split_sha256")
    if (
        hashlib.sha256(json_bytes(s)).hexdigest() != declared
        or declared != cfg["split_sha256"]
        or s["dataset"]["sha256"] != cfg["dataset_sha256"]
        or s["dataset"]["revision"] != cfg["dataset_revision"]
        or any(s["overlap"].values())
    ):
        raise ValueError("frozen source/split fingerprint or overlap mismatch")
    return s


def scoped_lines(path: Path, allowed: set[str]) -> Iterator[dict]:
    """Use the prompt key in the hash-verified compact ledger before JSON decoding."""
    with path.open("rb") as stream:
        for line in stream:
            match = PROMPT_KEY.search(line)
            if not match:
                raise ValueError(f"missing partition key in {path.name}")
            if match[1].decode() in allowed:
                yield json.loads(line)


def prepare_export(root: Path, cfg: dict) -> dict:
    s = manifest(root, cfg)
    processed = root / "data/processed/rewardbench"
    dev = processed / "development"
    audit = json.loads((dev / "audit.json").read_bytes())
    allowed = set(json.loads((dev / "prompt_inventory.json").read_bytes()))
    if (
        allowed != {p for p, v in s["prompts"].items() if v["partition"] in PARTITIONS}
        or audit["scope"] != "development (train + validation)"
        or audit["split_sha256"] != cfg["split_sha256"]
        or audit["dataset_sha256"] != cfg["dataset_sha256"]
    ):
        raise ValueError("development export differs from frozen population")
    if checksum(root / "data/raw" / s["dataset"]["filename"]) != cfg["dataset_sha256"]:
        raise ValueError("raw snapshot checksum mismatch")
    provenance = json.loads((root / "reports/evidence/provenance.json").read_bytes())
    lineage = processed / "lineage"
    for name in ("clips.json", "rows.jsonl", "consensus.jsonl"):
        if checksum(lineage / name) != provenance["lineage_sha256"][name]:
            raise ValueError(f"changed Phase 2 lineage: {name}")
    clips = json.loads((lineage / "clips.json").read_bytes())
    rows = {r["row_id"]: r for r in scoped_lines(lineage / "rows.jsonl", allowed)}
    parts: dict[str, list[Edge]] = {k: [] for k in PARTITIONS}
    consumed = set()
    for rec in scoped_lines(lineage / "consensus.jsonl", allowed):
        p = rec["prompt_id"]
        meta = s["prompts"][p]
        annotations = []
        names = set()
        for rid in rec["rows"]:
            row = rows[rid]
            if (
                rid in consumed
                or row["prompt_id"] != p
                or row["comparison_id"] != rec["comparison_id"]
            ):
                raise ValueError("broken consensus row lineage")
            consumed.add(rid)
            annotations.append((rid, row["labels"]["Overall"]))
            names.add((clips[row["left_clip"]]["model"], clips[row["right_clip"]]["model"]))
        if len(names) != 1:
            raise ValueError("inconsistent generator identities within a comparison")
        a, b = names.pop()
        present = {label for _, label in annotations} - {""}
        expected = None if len(present) > 1 else next(iter(present), "")
        if expected != rec["labels"]["Overall"] or a >= b or rec["same_model"]:
            raise ValueError("unexpected reconciled edge or within-model comparison in release")
        parts[meta["partition"]].append(
            Edge(
                meta["partition"],
                p,
                meta["group"],
                rec["comparison_id"],
                a,
                b,
                expected,
                tuple(annotations),
            )
        )
    if consumed != rows.keys() or len(rows) != audit["rows"]:
        raise ValueError("incomplete development lineage")
    combined = Counter(e.label for edges in parts.values() for e in edges)
    phase2 = audit["eligible_consensus"]["Overall"]
    if any(
        combined[k] != phase2.get(alias, 0)
        for k, alias in [
            ("A", "A"),
            ("B", "B"),
            ("same", "same"),
            ("", "missing"),
            (None, "conflict"),
        ]
    ):
        raise ValueError("development reconciliation differs from Phase 2")
    digests = {}
    for part, edges in parts.items():
        data = b"".join(json_bytes(asdict(r)) for r in sorted(edges, key=lambda r: r.comparison))
        digests[part] = hashlib.sha256(data).hexdigest()
        if "export_sha256" in cfg and digests[part] != cfg["export_sha256"][part]:
            raise ValueError(f"unexpected {part} projection digest")
        save(dev / f"{part}_overall.jsonl", data)
    return digests


def read_edges(root: Path, cfg: dict, part: str) -> list[Edge]:
    if part not in PARTITIONS:
        raise ValueError("modeling supports only train or validation")
    s = manifest(root, cfg)
    path = root / f"data/processed/rewardbench/development/{part}_overall.jsonl"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != cfg["export_sha256"][part]:
        raise ValueError(f"changed {part} modeling export")
    edges = []
    for line in data.splitlines():
        rec = json.loads(line)
        if s["prompts"].get(rec["prompt"]) != {"group": rec["group"], "partition": part}:
            raise ValueError("record crosses frozen partition or group")
        rec["annotations"] = tuple(tuple(x) for x in rec["annotations"])
        edges.append(Edge(**rec))
    enforce_partition(edges, part)
    counts = population(edges)
    for key in ("rows", "prompts", "groups"):
        if counts[key] != s["coverage"][part][key]:
            raise ValueError(f"incorrect {part} {key}")
    return edges


def membership(edges: Iterable[Edge]) -> dict[str, int]:
    items = list(edges)
    return {
        "comparisons": len(items),
        "prompts": len({e.prompt for e in items}),
        "groups": len({e.group for e in items}),
    }


def population(edges: Sequence[Edge]) -> dict:
    annotations = [label for e in edges for _, label in e.annotations]
    if len({e.comparison for e in edges}) != len(edges):
        raise ValueError("repeated reconciled comparison")
    return {
        **membership(edges),
        "rows": len(annotations),
        "duplicates": len(annotations) - len(edges),
        "raw_labels": dict(Counter(annotations)),
        "repeats": [asdict(e) for e in edges if len(e.annotations) > 1],
        "missing": sum(e.label == "" for e in edges),
        "conflicts": sum(e.label is None for e in edges),
        "ties": sum(e.label == "same" for e in edges),
        "binary": membership(e for e in edges if e.label in ("A", "B")),
        "three_class": membership(e for e in edges if e.label in CLASSES),
    }


def complete_slates(edges: Sequence[Edge], registry: Sequence[str]) -> dict[str, dict[str, float]]:
    required = set(combinations(sorted(registry), 2))
    per_prompt: dict[str, dict[tuple[str, str], str]] = defaultdict(dict)
    for e in edges:
        if e.label in CLASSES:
            pair = (e.a, e.b)
            if pair in per_prompt[e.prompt]:
                raise ValueError("ambiguous multiple usable clips per model matchup")
            per_prompt[e.prompt][pair] = e.label
    slates = {}
    for p, pairs in per_prompt.items():
        if pairs.keys() != required:
            continue
        credit = dict.fromkeys(registry, 0.0)
        for (a, b), label in pairs.items():
            win = {"A": 1.0, "B": 0.0, "same": 0.5}[label]
            credit[a] += win
            credit[b] += 1 - win
        slates[p] = {m: c / (len(registry) - 1) for m, c in credit.items()}
    return slates
