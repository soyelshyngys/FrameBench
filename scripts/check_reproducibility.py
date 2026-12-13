"""Replay Phase 2 twice in fresh directories and compare every emitted artifact."""

import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from framebench.dataset import checksum

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    maps = []
    runs = []
    with TemporaryDirectory(prefix="framebench-replay-") as tmp:
        for seed in (37, 128):
            out = Path(tmp) / str(seed)
            frozen = out / "split.json"
            cmd = [
                sys.executable,
                str(ROOT / "scripts/dataset.py"),
                "run",
                "--figures",
                "--output",
                str(out),
                "--frozen",
                str(frozen),
            ]
            start = perf_counter()
            subprocess.run(
                cmd,
                check=True,
                stdout=subprocess.DEVNULL,
                env=os.environ | {"PYTHONHASHSEED": str(seed)},
            )
            runs.append({"seconds": round(perf_counter() - start, 3), "PYTHONHASHSEED": seed})
            maps.append(
                {str(p.relative_to(out)): checksum(p) for p in out.rglob("*") if p.is_file()}
            )
    differences = {k for k in maps[0].keys() | maps[1].keys() if maps[0].get(k) != maps[1].get(k)}
    if differences:
        raise SystemExit(f"Replays differ for {sorted(differences)}")
    if maps[0]["split.json"] != checksum(ROOT / "experiments/rewardbench-v1/split.json"):
        raise SystemExit("Replayed split differs from repository freeze")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    print(
        json.dumps(
            {
                "artifacts": maps[0],
                "runs": runs,
                "machine": platform.machine(),
                "system": platform.system(),
                "python": platform.python_version(),
                "base_commit": commit,
                "working_tree_modified": dirty,
                "command": (
                    "python scripts/dataset.py run --figures --output OUT --frozen MANIFEST"
                ),
                "execution_mode": "offline metadata audit",
                "clock": "perf_counter wall seconds including subprocess startup",
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
