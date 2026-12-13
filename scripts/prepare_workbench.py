"""Reproduce the outcome-free workbench catalog from the verified local Phase 2 lineage."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from framebench.dataset import checksum, json_bytes, save
from framebench.readout.frozen import GRID, INPUTS, LINEAGE, A, B, file_json, registered

ROOT = Path(__file__).resolve().parents[1]
REVISION = "6efea56"
CATALOG = Path("experiments/workbench-v1")


def prepare(root: Path, output: Path) -> None:
    paths = [
        INPUTS,
        A / "fit.json",
        A / "results.json",
        B / "fit.json.gz",
        GRID,
        Path("reports/evidence/phase3c/results.json"),
        Path("configs/phase3c.toml"),
        Path("experiments/rewardbench-v1/split.json"),
        Path("reports/evidence/prompt_inventory.json"),
    ]
    hashes = {str(path): registered(root, REVISION, path) for path in paths}
    inventory = file_json(root / INPUTS)
    for name in ("prompts.json", "clips.json", "rows.jsonl"):
        if checksum(root / LINEAGE / name) != inventory["lineage_sha256"][name]:
            raise ValueError(f"changed lineage: {name}")
    owners = file_json(root / paths[-2])["prompts"]
    audit = file_json(root / paths[-1])
    texts = file_json(root / LINEAGE / "prompts.json")
    clips = file_json(root / LINEAGE / "clips.json")
    cells: dict[str, dict[str, str]] = defaultdict(dict)
    with (root / LINEAGE / "rows.jsonl").open("rb") as stream:
        for line in stream:
            row = json.loads(line)
            p = row["prompt_id"]
            if owners[p]["partition"] != "validation":
                continue
            for cid in (row["left_clip"], row["right_clip"]):
                model = clips[cid]["model"]
                if cells[p].setdefault(model, cid) != cid:
                    raise ValueError("ambiguous prompt–generator cell")
    catalog = {
        "validation": {
            p: {
                "prompt": texts[p],
                "clips": cells[p],
                "group": owners[p]["group"],
                "complete": audit[p]["overall_eligible_model_pairs"] == 66 and len(cells[p]) == 12,
            }
            for p in sorted(cells)
        },
        "test_text": {p: texts[p] for p, v in owners.items() if v["partition"] == "test"},
    }
    # Only membership enters the catalog. Credits remain in the original research archive.
    complete = {p for p, row in catalog["validation"].items() if row["complete"]}
    if complete != file_json(root / A / "results.json")["slates"]["observations"].keys():
        raise ValueError("eligible slates differ from the frozen evaluation")
    save(output / "cases.json", json_bytes(catalog))
    save(
        output / "manifest.json",
        json_bytes(
            {
                "research_commit": REVISION,
                "files_sha256": hashes,
                "catalog_sha256": checksum(output / "cases.json"),
                "lineage_sha256": inventory["lineage_sha256"],
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / CATALOG)
    prepare(ROOT, parser.parse_args().output)
