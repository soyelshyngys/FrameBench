"""Acquire pinned metadata or reproduce the offline Rapidata pilot design and audit."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from framebench.dataset import json_bytes, save
from framebench.modern.acquire import acquire, verify
from framebench.modern.design import design, unordered
from framebench.modern.rapidata import audit

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/modern-v2"
DATA = ROOT / "data/modern-v2"
FROZEN = ROOT / "experiments/modern-v2/rapidata"
VERSION = "v1.5.5"
INPUTS = (
    "prompt,criterion,chosen_model_id,rejected_model_id,"
    "chosen_file,rejected_file,chosen_video,rejected_video"
)


def read_table(path: Path, *, inputs: bool = False) -> list[dict]:
    # Query only the verified local file. No external URLs are dereferenced.
    columns = INPUTS if inputs else "*"
    output = subprocess.check_output(
        [
            "duckdb",
            "-init",
            os.devnull,
            "-json",
            "-c",
            f"SELECT {columns} FROM read_parquet('train.parquet')",
        ],
        cwd=path.parent,
    )
    return json.loads(output)


def reproduce(source: dict, freeze: bool) -> dict:
    if subprocess.check_output(["duckdb", "--version"], text=True).split()[0] != VERSION:
        raise ValueError(f"Use DuckDB CLI {VERSION} for this snapshot")
    base = DATA / "rapidata" / source["revision"]
    for name, entry in source["metadata"].items():
        verify((base / name).read_bytes(), entry)
    pairs = base / "data/pairs/train.parquet"
    families = json.loads((CONFIG / "rapidata_families.json").read_bytes())
    matches = [unordered(r) for r in read_table(pairs, inputs=True)]
    manifest = design(matches, families, source)
    dest = FROZEN / "split.json"
    if freeze and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            pending = Path(tmp) / "split.json"
            pending.write_bytes(json_bytes(manifest))
            try:
                os.link(pending, dest)
            except FileExistsError:
                pass  # A concurrent freeze must also pass the comparison below.
    if dest.read_bytes() != json_bytes(manifest):
        raise ValueError("Existing freeze differs from the input-only design")
    if freeze:
        return {"split_sha256": manifest["split_sha256"], "overlaps": manifest["overlaps"]}
    result = audit(
        read_table(pairs),
        read_table(base / "data/models/train.parquet"),
        manifest["common_alignment_cohort"],
    )
    result.update(
        revision=source["revision"], duckdb=VERSION, split_sha256=manifest["split_sha256"]
    )
    save(base / "audit.json", json_bytes(result))
    evidence = FROZEN / "inventory.json"
    if evidence.exists() and evidence.read_bytes() != json_bytes(result):
        raise ValueError("Audit differs from reviewed inventory")
    return {k: result[k] for k in ("rows", "votes", "distinct_pairs", "errors", "model_table")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("acquire").add_argument("source", choices=("datapoint", "rapidata"))
    sub.add_parser("freeze")
    sub.add_parser("audit")
    args = parser.parse_args()
    sources = json.loads((CONFIG / "sources.json").read_bytes())
    try:
        if args.action == "acquire":
            result = acquire(DATA, sources, args.source)
        else:
            result = reproduce(sources["rapidata"], args.action == "freeze")
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
