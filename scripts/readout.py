"""Preregistered Phase 3C readout. Preflight, freeze, and score are separate stages."""

import argparse
import gzip
import json
import platform
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from framebench.dataset import checksum, json_bytes, save
from framebench.readout.frozen import GRID, INPUTS, SEAL, freeze, load, open_frozen_grid
from framebench.readout.scoring import evaluate, preflight, project
from framebench.readout.verification import independently_verify

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["preflight", "freeze", "score", "verify"])
    parser.add_argument("--out", type=Path, default=ROOT / "experiments/runs/phase3c")
    args = parser.parse_args()
    start = perf_counter()
    f = load(ROOT)
    if args.stage == "preflight":
        preflight(ROOT, f)
    elif args.stage == "freeze":
        freeze(ROOT, f)
    else:
        grid = open_frozen_grid(ROOT, f)
        if args.stage == "score":
            edges = project(ROOT, f, "test")
            result = evaluate(grid, edges, f.owners("test"), "test", f.cfg)
            result["prediction_sha256"] = checksum(ROOT / GRID)
            result["input_manifest_sha256"] = checksum(ROOT / INPUTS)
            result["bootstrap"] = {
                "replicates": f.cfg["bootstrap_replicates"],
                "seed": f.cfg["bootstrap_seed"],
            }
            rows = [asdict(e) for e in edges]
            data = gzip.compress(b"".join(json_bytes(r) for r in rows), mtime=0)
            result_path = args.out / "results.json"
            if result_path.exists() and result_path.read_bytes() != json_bytes(result):
                raise ValueError(
                    "preserving initial result; use a new run directory for any correction"
                )
            save(args.out / "observed_edges.jsonl.gz", data)
            save(result_path, json_bytes(result))
            if result["slates"]["estimable"]:
                from framebench.readout.figures import render

                render(result, args.out / "figures")
        else:
            with gzip.open(args.out / "observed_edges.jsonl.gz", "rt") as stream:
                rows = [json.loads(line) for line in stream]
            result = json.loads((args.out / "results.json").read_bytes())
            if result["prediction_sha256"] != checksum(ROOT / GRID):
                raise ValueError("result does not match frozen predictions")
            check = independently_verify(grid, rows, result, f.cfg)
            save(args.out / "verification.json", json_bytes(check))
    seconds = perf_counter() - start
    receipt = {
        "stage": args.stage,
        "seconds": seconds,
        "mode": "offline CPU",
        "command": sys.argv,
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "system": platform.platform(),
        "python": sys.version,
        "versions": f.inventory["versions"],
    }
    if args.stage in ("score", "verify"):
        receipt["freeze_sha256"] = checksum(ROOT / SEAL)
    save(args.out / (args.stage + "_receipt.json"), json_bytes(receipt))
    print(json.dumps({"event": args.stage + "_complete", "seconds": seconds}))


if __name__ == "__main__":
    main()
