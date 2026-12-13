"""Rapidata-only projection. The pilot runner has no mixed-partition reader."""

import hashlib
import json
import os
import subprocess
from dataclasses import asdict
from pathlib import Path

from framebench.dataset import checksum, identifier, json_bytes, save
from framebench.development import PARTITIONS
from framebench.modern.preferences import Vote, canonical, edges, require


def load_split(root: Path, cfg: dict) -> dict:
    path = root / "experiments/modern-v2/rapidata/split.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != cfg["split_file_sha256"]:
        raise ValueError("Frozen pilot manifest changed")
    split = json.loads(raw)
    if split["revision"] != cfg["revision"] or any(split["overlaps"].values()):
        raise ValueError("Invalid source revision or leakage")
    return split


def export_path(root: Path, part: str) -> Path:
    if part not in PARTITIONS:
        raise ValueError("Development partitions only")
    return root / "data/modern-v2/development/rapidata" / (part + ".jsonl")


def validate(rows: list[Vote], split: dict, part: str) -> None:
    require(rows, part)
    allowed = {p: v["group"] for p, v in split["assignments"].items() if v["partition"] == part}
    if any(allowed.get(r.prompt) != r.group for r in rows) or {r.prompt for r in rows} != set(
        allowed
    ):
        raise ValueError("Wrong prompt or group for frozen partition")
    edges(rows, split["common_alignment_cohort"])


def read_development(root: Path, cfg: dict, split: dict, part: str) -> list[Vote]:
    raw = export_path(root, part).read_bytes()
    if hashlib.sha256(raw).hexdigest() != cfg["exports"][part]:
        raise ValueError("Development export checksum mismatch")
    rows = [Vote(**json.loads(line)) for line in raw.splitlines()]
    validate(rows, split, part)
    return rows


def adapt(row: dict, split: dict, part: str) -> Vote:
    p = row["pid"]
    owner = split["assignments"][p]
    if part not in PARTITIONS or owner["partition"] != part:
        raise ValueError("Refusing non-development or misassigned prompt")
    if row["criterion"] != "alignment":
        raise ValueError("Expected alignment")
    sides = []
    for prefix in ("chosen", "rejected"):
        model = row[prefix + "_model_id"]
        if model not in split["common_alignment_cohort"]:
            raise ValueError("Outside the cohort")
        sides.append((model, identifier("clip", row[prefix + "_file"]), row[prefix + "_votes"]))
    vote = canonical(part, owner["group"], p, *sides)
    if vote.total != row["total_votes"]:
        raise ValueError("Vote sum mismatch")
    return vote


def project(path: Path, split: dict, part: str) -> list[Vote]:
    if part not in PARTITIONS:
        raise ValueError("Development partitions only")
    prompts = [p for p, v in split["assignments"].items() if v["partition"] == part]
    cohort = split["common_alignment_cohort"]
    # Only the pinned IDs enter SQL. Never interpolate dataset text or a user-provided path.
    query = f"""
        SELECT sha256(prompt) AS pid, criterion, chosen_model_id, rejected_model_id,
               chosen_file, rejected_file, chosen_votes, rejected_votes, total_votes
        FROM read_parquet('train.parquet')
        WHERE sha256(prompt) IN {tuple(prompts)}
          AND criterion='alignment'
          AND chosen_model_id IN {tuple(cohort)}
          AND rejected_model_id IN {tuple(cohort)}
    """
    data = subprocess.check_output(
        ["duckdb", "-init", os.devnull, "-json", "-c", query], cwd=path.parent
    )
    rows = sorted(adapt(r, split, part) for r in json.loads(data))
    validate(rows, split, part)
    return rows


def prepare(root: Path, cfg: dict, split: dict) -> dict:
    base = root / "data/modern-v2/rapidata" / split["revision"]
    path = base / "data/pairs/train.parquet"
    if checksum(path) != split["pairs_sha256"]:
        raise ValueError("Wrong source file")
    version = subprocess.check_output(["duckdb", "--version"], text=True).strip()
    if version.split()[0] != "v1.5.5":
        raise ValueError("Use DuckDB CLI v1.5.5")
    digests = {}
    clips = set()
    for part in PARTITIONS:
        rows = project(path, split, part)
        ids = {c for r in rows for c in (r.clip_a, r.clip_b)}
        if ids & clips:
            raise ValueError("Cross-partition clip")
        clips.update(ids)
        payload = b"".join(json_bytes(asdict(row)) for row in rows)
        digests[part] = hashlib.sha256(payload).hexdigest()
        if digests[part] != cfg["exports"][part]:
            raise ValueError("Unexpected projection digest")
        save(export_path(root, part), payload)
    return {"duckdb": version, "exports": digests}
