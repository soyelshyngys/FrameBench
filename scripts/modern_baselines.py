"""Run the offline Rapidata pilot from pinned development-only projections."""

import argparse
import json
import platform
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from framebench.dataset import checksum, json_bytes, save
from framebench.modern.development import load_split, prepare, read_development
from framebench.modern.pilot import run

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/modern-v2/pilot.toml"
OUT = ROOT / "experiments/runs/modern-v2/rapidata"


def manifest(split: dict, cfg: dict, result: Path) -> dict:
    files = [
        CONFIG,
        ROOT / "uv.lock",
        ROOT / "docs/modern-v2/protocol.md",
        ROOT / "docs/modern-v2/pilot.md",
        ROOT / "experiments/modern-v2/rapidata/split.json",
        Path(__file__).resolve(),
    ]
    package = ROOT / "src/framebench"
    files.extend(
        package / name
        for name in (
            "dataset.py",
            "baseline_evaluation.py",
            "baselines.py",
            "development.py",
            "modern/development.py",
            "modern/preferences.py",
            "modern/pilot.py",
            "modern/figures.py",
        )
    )
    return dict(
        mode="offline development replay",
        source=split["source"],
        revision=split["revision"],
        split_sha256=split["split_sha256"],
        pairs_sha256=split["pairs_sha256"],
        config=cfg,
        inputs={str(p.relative_to(ROOT)): checksum(p) for p in files},
        python=platform.python_version(),
        numpy=version("numpy"),
        results_sha256=checksum(result),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "run"))
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--figures", action="store_true")
    args = parser.parse_args()
    cfg = tomllib.loads(CONFIG.read_text())
    split = load_split(ROOT, cfg)
    if args.stage == "prepare":
        print(json.dumps({"event": "development_prepared", **prepare(ROOT, cfg, split)}))
        return
    start = perf_counter()
    inputs = [read_development(ROOT, cfg, split, p) for p in ("train", "validation")]
    results = run(*inputs, split["common_alignment_cohort"], cfg)
    path = args.out / "results.json"
    save(path, json_bytes(results))
    record = manifest(split, cfg, path)
    if args.figures:
        from framebench.modern.figures import render

        figures = render(results, args.out / "figures")
        record["figures_sha256"] = {p.name: checksum(p) for p in figures}
    save(args.out / "manifest.json", json_bytes(record))
    receipt = dict(
        command=["python", "scripts/modern_baselines.py", *sys.argv[1:]],
        seconds=perf_counter() - start,
        hardware=platform.machine(),
        system=platform.system(),
        git_revision=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        dirty=bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
        matplotlib=version("matplotlib") if args.figures else None,
    )
    save(args.out / "runtime.json", json_bytes(receipt))
    print(
        json.dumps(
            {
                "event": "pilot_complete",
                "results_sha256": record["results_sha256"],
                "seconds": receipt["seconds"],
            }
        )
    )


if __name__ == "__main__":
    main()
