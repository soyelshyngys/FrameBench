"""Fit or evaluate the preregistered offline Phase 3B study."""

import argparse
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from framebench.dataset import json_bytes, save
from framebench.routing_evaluation import evaluate
from framebench.routing_study import train

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fit", "evaluate", "run"])
    parser.add_argument("--out", type=Path, default=ROOT / "experiments/runs/phase3b")
    parser.add_argument("--figures", action="store_true")
    args = parser.parse_args()
    start = perf_counter()
    durations = {}
    for command, fn in (("fit", train), ("evaluate", evaluate)):
        if args.command in (command, "run"):
            t = perf_counter()
            fn(ROOT, args.out)
            durations[command] = perf_counter() - t
            print(
                json.dumps({"event": command + "_complete", "seconds": durations[command]}),
                flush=True,
            )
    if args.figures and args.command in ("run", "evaluate"):
        from framebench.routing_figures import render

        render(json.loads((args.out / "results.json").read_bytes()), args.out / "figures")
    receipt = {
        "command": sys.argv,
        "mode": "offline CPU replay",
        "seconds": perf_counter() - start,
        "stage_seconds": durations,
        "python": sys.version,
        "system": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "dirty": subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=ROOT, text=True
        ).splitlines(),
        "environment": {
            key: os.getenv(key)
            for key in ("PYTHONHASHSEED", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
        },
        "versions": {key: version(key) for key in ("numpy", "scipy", "framebench")},
    }
    if args.figures:
        receipt["versions"]["matplotlib"] = version("matplotlib")
    save(args.out / f"{args.command}_receipt.json", json_bytes(receipt))


if __name__ == "__main__":
    main()
