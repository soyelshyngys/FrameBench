"""FrameBench metadata acquisition, validation, audit and frozen-split commands."""

import argparse
import csv
import json
import tomllib
from pathlib import Path

from framebench.dataset import acquire, checksum, json_bytes, load_dataset, save
from framebench.pipeline import freeze, prepare_split, verify_frozen, write_audit, write_lineage

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["acquire", "validate", "eda", "split", "verify-split", "run"]
    )
    parser.add_argument("--config", type=Path, default=ROOT / "configs/research.toml")
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/rewardbench")
    parser.add_argument("--frozen", type=Path, help="split manifest (default: repository freeze)")
    parser.add_argument(
        "--scope",
        choices=("development", "inventory"),
        default="development",
        help="EDA scope; run always reproduces the all-data descriptive inventory",
    )
    parser.add_argument(
        "--figures", action="store_true", help="render vector PDFs with the figures extra"
    )
    args = parser.parse_args()
    config = tomllib.loads(args.config.read_text())
    source = config["dataset"]
    path = args.csv or ROOT / "data/raw" / source["filename"]
    out = args.output
    frozen = args.frozen or ROOT / "experiments/rewardbench-v1/split.json"
    try:
        if args.command in ("acquire", "run"):
            acquire(path, source)
        ds = load_dataset(path, source["sha256"])
        result = {"event": args.command, "rows": len(ds.rows), "dataset_sha256": source["sha256"]}
        if args.command in ("validate", "run"):
            hashes = write_lineage(ds, out / "lineage")
            provenance = {
                "source": source,
                "license": "Apache-2.0 (publisher declaration)",
                "upstream_split": "eval",
                "bytes": path.stat().st_size,
                "rows": len(ds.rows),
                "mode": "offline metadata audit",
                "schema_version": 1,
                "config_sha256": checksum(args.config),
                "uv_lock_sha256": checksum(ROOT / "uv.lock"),
                "implementation": {
                    p.name: checksum(p) for p in sorted((ROOT / "src/framebench").glob("*.py"))
                },
                "cli_sha256": checksum(Path(__file__)),
                "lineage_sha256": hashes,
            }
            save(out / "provenance.json", json_bytes(provenance))
        if args.command in ("eda", "run", "split", "verify-split"):
            grouping, manifest = prepare_split(ds, config)
            if args.command in ("verify-split", "eda"):
                verify_frozen(frozen, ds, grouping, manifest)
            if args.command == "run":
                write_audit(ds, grouping, manifest, out / "inventory", False, args.figures)
            if args.command in ("split", "run"):
                freeze(frozen, ds, grouping, manifest)
                save(out / "group_edges.json", json_bytes(grouping.edges))
            if args.command == "eda":
                summary = write_audit(
                    ds,
                    grouping,
                    manifest,
                    out / args.scope,
                    args.scope == "development",
                    args.figures,
                )
                result.update(rows=summary["rows"], scope=summary["scope"])
            result["split_sha256"] = manifest["split_sha256"]
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
