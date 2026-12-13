"""Freeze development predictions first. Replay them in a separate invocation."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from framebench.dataset import checksum, json_bytes, save
from framebench.modern.development import load_split, read_development
from framebench.modern.interactions import prompt_text
from framebench.modern.lexical_study import freeze, replay
from framebench.modern.pilot import folds

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "experiments/modern-v2/rapidata"
OUT = ROOT / "experiments/runs/modern-v2/lexical"
REGISTRATION = "f1e9954fc93322652727928d48157e68ef4344dc"
FOLDS = "5e845bec7cb1b318b55f6a5c42079a66ff64753bd563f4679a3d9dcf7bc5b8c5"


def inputs() -> dict:
    baseline = json.loads((DATA / "baselines/manifest.json").read_bytes())
    if any(checksum(ROOT / n) != v for n, v in baseline["inputs"].items()):
        raise ValueError("Phase 6B inputs changed")
    files = [
        "configs/modern-v2/lexical.toml",
        "docs/modern-v2/lexical.md",
        "src/framebench/lexical.py",
        "scripts/modern_lexical.py",
        "src/framebench/modern/interactions.py",
        "src/framebench/modern/lexical_eval.py",
        "src/framebench/modern/lexical_study.py",
        "experiments/modern-v2/rapidata/baselines/manifest.json",
    ]
    return baseline["inputs"] | {f: checksum(ROOT / f) for f in files}


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def execute(stage: str, out: Path) -> dict:
    config = ROOT / "configs/modern-v2"
    cfg = tomllib.loads((config / "pilot.toml").read_text()) | tomllib.loads(
        (config / "lexical.toml").read_text()
    )
    split = load_split(ROOT, cfg)
    registry = split["common_alignment_cohort"]
    sources = inputs()
    for path in ("configs/modern-v2/lexical.toml", "docs/modern-v2/lexical.md"):
        if hashlib.sha256(git("show", f"{REGISTRATION}:{path}")).hexdigest() != sources[path]:
            raise ValueError("Registration changed")
    train = read_development(ROOT, cfg, split, "train")
    if hashlib.sha256(json_bytes(folds(train, cfg))).hexdigest() != FOLDS:
        raise ValueError("Training folds changed")
    lock = out / "freeze.json"
    if stage == "freeze":
        duckdb = subprocess.check_output(["duckdb", "--version"], text=True).strip()
        if duckdb.split()[0] != "v1.5.5":
            raise ValueError("Expected DuckDB CLI v1.5.5")
        texts = {part: prompt_text(ROOT, split, part) for part in ("train", "validation")}
        objects = freeze(train, texts["train"], texts["validation"], registry, cfg)
        for key, value in objects.items():
            save(out / (key + ".json"), json_bytes(value))
        record = dict(
            mode="offline Rapidata alignment development",
            registration=REGISTRATION,
            inputs=sources,
            config=cfg,
            revision=split["revision"],
            pairs_sha256=split["pairs_sha256"],
            split_sha256=split["split_sha256"],
            folds_sha256=FOLDS,
            text_sha256={k: hashlib.sha256(json_bytes(v)).hexdigest() for k, v in texts.items()},
            duckdb=duckdb,
            python=platform.python_version(),
            packages={k: version(k) for k in ("numpy", "scipy", "matplotlib")},
            frozen={k: checksum(out / (k + ".json")) for k in objects},
        )
        save(lock, json_bytes(record))
        return dict(selected_l2=objects["fit"]["selected_l2"], freeze_sha256=checksum(lock))
    if stage != "score":
        raise ValueError("Development stages only")
    record = json.loads(lock.read_bytes())
    actual = {k: checksum(out / (k + ".json")) for k in ("cv", "fit", "predictions")}
    if record["inputs"] != sources or record["frozen"] != actual or record["config"] != cfg:
        raise ValueError("Frozen predictions or inputs changed")
    if checksum(DATA / "baselines/results.json") != cfg["baseline_sha256"]:
        raise ValueError("Archived baseline changed")
    validation = read_development(ROOT, cfg, split, "validation")
    cv = json.loads((out / "cv.json").read_bytes())
    preds = json.loads((out / "predictions.json").read_bytes())
    result = replay(train, validation, registry, cfg, cv, preds)
    save(out / "results.json", json_bytes(result))
    manifest = dict(
        freeze_sha256=checksum(lock),
        results_sha256=checksum(out / "results.json"),
        baseline_sha256=result["reproduced_sha256"],
    )
    save(out / "manifest.json", json_bytes(manifest))
    return manifest | dict(decision=result["decision"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["freeze", "score"])
    parser.add_argument("--repeat", action="store_true")
    args = parser.parse_args()
    out = OUT / ("repeat" if args.repeat else "primary")
    start = perf_counter()
    summary = execute(args.stage, out)
    receipt = dict(
        seconds=perf_counter() - start,
        command=["python", "scripts/modern_lexical.py", *sys.argv[1:]],
        revision=git("rev-parse", "HEAD").decode().strip(),
        dirty=bool(git("status", "--porcelain")),
        hardware=platform.machine(),
        system=platform.system(),
    )
    save(out / (args.stage + "_runtime.json"), json_bytes(receipt))
    print(json.dumps(dict(event="lexical_" + args.stage, seconds=receipt["seconds"], **summary)))


if __name__ == "__main__":
    main()
