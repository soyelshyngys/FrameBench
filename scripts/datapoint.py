"""Audit verified Datapoint inputs or prepare isolated development projections."""

import argparse
import csv
import io
import json
import os
import tempfile
from pathlib import Path

from framebench.dataset import checksum, json_bytes
from framebench.modern.datapoint import audit, structure, verified

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/modern-v2"
DATA = ROOT / "data/modern-v2"
ARCHIVE = ROOT / "experiments/modern-v2/datapoint"


def evidence(directory: Path, source: dict, families: dict) -> dict[str, bytes]:
    manifest = verified(directory, source)
    split, info = structure(directory, source, families)
    inventory = audit(directory, manifest, split, info)
    matrix = io.StringIO()
    writer = csv.writer(matrix, lineterminator="\n")
    models = sorted(split["coverage"]["all"]["matchup_counts"])
    writer.writerow(["generator", *models])
    for model in models:
        row = split["coverage"]["all"]["matchup_counts"][model]
        writer.writerow([model, *[row[b] for b in models]])
    return {
        "split.json": json_bytes(split),
        "inventory.json": json_bytes(inventory),
        "manifest.json": json_bytes(manifest),
        "coverage.csv": matrix.getvalue().encode(),
    }


def preserve(path: Path, content: bytes, freeze: bool) -> None:
    if freeze and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as stage:
            file = Path(stage) / path.name
            file.write_bytes(content)
            try:
                os.link(file, path)
            except FileExistsError:
                pass
    if not path.exists() or path.read_bytes() != content:
        raise ValueError("Missing or changed Datapoint evidence: " + path.name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "verify", "development"))
    args = parser.parse_args()
    config = CONFIG / "sources.json"
    if checksum(config) != "4ddc7167d9e4b21e2a958937dfd2d8722ea8c78f4468bf64d76ddab8e3d3e0ad":
        raise ValueError("Pinned sources changed")
    source = json.loads(config.read_bytes())["datapoint"]
    directory = DATA / "datapoint" / source["revision"]
    if args.stage == "development":
        from framebench.modern.datapoint_export import prepare

        result = prepare(directory, source, ARCHIVE, DATA / "development/datapoint")
    else:
        families = json.loads((CONFIG / "datapoint_families.json").read_bytes())
        contents = evidence(directory, source, families)
        for name, content in contents.items():
            preserve(ARCHIVE / name, content, args.stage == "freeze")
        result = {name: checksum(ARCHIVE / name) for name in contents}
    print(json.dumps(dict(event="datapoint_" + args.stage, sha256=result), sort_keys=True))


if __name__ == "__main__":
    main()
