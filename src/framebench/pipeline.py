"""Materialize a verified dataset, lineage, audit and frozen research partition."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from framebench import prompts
from framebench.audit import audit
from framebench.dataset import DIMS, Dataset, annotations, checksum, json_bytes, save
from framebench.prompts import Grouping, group_prompts
from framebench.splits import split_manifest, verify_assignments


def prepare_split(ds: Dataset, config: dict) -> tuple[Grouping, dict]:
    g = config["grouping"]
    grouping = group_prompts(ds, g["jaccard"], g["sequence"], g["candidate_floor"])
    return grouping, split_manifest(ds, grouping.group, config, checksum(Path(prompts.__file__)))


def verify_frozen(path: Path, ds: Dataset, grouping: Grouping, expected: dict) -> None:
    stored = json.loads(path.read_bytes())
    declared = stored.pop("split_sha256")
    if hashlib.sha256(json_bytes(stored)).hexdigest() != declared:
        raise ValueError("split checksum mismatch")
    assignments = stored["prompts"]
    verify_assignments(ds, grouping.group, {p: v["partition"] for p, v in assignments.items()})
    if {**stored, "split_sha256": declared} != expected:
        raise ValueError("frozen split disagrees with pinned data, rules or assignments")


def freeze(path: Path, ds: Dataset, grouping: Grouping, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Link a fully written temp file to avoid overwriting another process's freeze.
    with TemporaryDirectory(dir=path.parent) as temp:
        candidate = Path(temp) / "manifest"
        candidate.write_bytes(json_bytes(manifest))
        try:
            path.hardlink_to(candidate)
        except FileExistsError:
            pass
    verify_frozen(path, ds, grouping, manifest)


def write_lineage(ds: Dataset, out: Path) -> dict[str, str]:
    records = []
    consensus = []
    for rows, votes in annotations(ds.rows):
        for row in rows:
            records.append(
                {
                    "row_id": row.id,
                    "record": row.record,
                    "prompt_id": row.prompt_id,
                    "comparison_id": row.comparison,
                    "left_clip": row.left.id,
                    "right_clip": row.right.id,
                    "swapped": row.swapped,
                    "labels": dict(zip(DIMS, row.labels, strict=True)),
                }
            )
        consensus.append(
            {
                "prompt_id": rows[0].prompt_id,
                "comparison_id": rows[0].comparison,
                "rows": sorted(r.id for r in rows),
                "same_model": rows[0].left.model == rows[0].right.model,
                "labels": dict(zip(DIMS, votes, strict=True)),
            }
        )
    files = {
        "rows.jsonl": b"".join(json_bytes(v) for v in sorted(records, key=lambda v: v["row_id"])),
        "consensus.jsonl": b"".join(json_bytes(v) for v in consensus),
        "clips.json": json_bytes({k: asdict(v) for k, v in ds.clips.items()}),
        "prompts.json": json_bytes(ds.prompts),
    }
    for name, data in files.items():
        save(out / name, data)
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}


def write_audit(
    ds: Dataset, grouping: Grouping, manifest: dict, out: Path, development: bool, figures: bool
) -> dict:
    if development:
        allowed = {p for p, v in manifest["prompts"].items() if v["partition"] != "test"}
        rows = [r for r in ds.rows if r.prompt_id in allowed]
        ds = Dataset(
            rows,
            {p: ds.prompts[p] for p in allowed},
            {c.id: c for r in rows for c in (r.left, r.right)},
        )
    a, profiles = audit(ds, grouping)
    if development:
        # The grouping audit searched the full input inventory. Keep the development
        # export free of neighbors chosen using held-out prompts.
        for profile in profiles.values():
            del profile["nearest_jaccard"], profile["nearest_prompt"]
    a["scope"] = (
        "development (train + validation)" if development else "all-data descriptive audit"
    )
    a["dataset_sha256"] = manifest["dataset"]["sha256"]
    a["split_sha256"] = manifest["split_sha256"]
    if not development:
        a["grouping"] = grouping.statistics
    save(out / "audit.json", json_bytes(a))
    save(out / "prompt_inventory.json", json_bytes(profiles))
    if figures:
        from framebench.figures import render

        render(a, manifest["coverage"], out / "figures", a["scope"].capitalize())
    return a
