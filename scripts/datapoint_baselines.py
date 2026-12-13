"""Offline Phase 6E. Raw runs never overwrite the reviewed evidence."""

import argparse
import json
import platform
import subprocess
import sys
import time
import tomllib
from importlib.metadata import version
from itertools import combinations
from pathlib import Path

from framebench.dataset import checksum, json_bytes, save
from framebench.modern.datapoint_baselines import cross_validate, load_votes, panel
from framebench.modern.datapoint_export import SPLIT_SHA256, allowed

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "experiments/modern-v2/datapoint"
EVIDENCE = ARCHIVE / "baselines"
RUNS = ROOT / "experiments/runs/modern-v2/datapoint-baselines"
DEV = ROOT / "data/modern-v2/development/datapoint"
CONFIG = ROOT / "configs/modern-v2/datapoint_baselines.toml"
SPEC = ROOT / "docs/modern-v2/datapoint_baselines.md"
FROZEN = ("cv.json", "fit.json", "predictions.json", "freeze.json")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def inputs() -> tuple[dict, dict, dict, dict]:
    cfg = tomllib.loads(CONFIG.read_text())
    files = {}
    for name, digest in cfg["sha256"].items():
        path = ARCHIVE / name
        if checksum(path) != digest:
            raise ValueError(f"Unverified input {name}")
        files[name] = json.loads(path.read_bytes())
    split = files["split.json"]
    if (
        cfg["sha256"]["split.json"] != SPLIT_SHA256
        or files["manifest.json"]["revision"] != split["revision"]
        or split["revision"] != cfg["revision"]
        or files["development.json"]["split_sha256"] != split["split_sha256"]
        or set(allowed(split, "train").values()) & set(allowed(split, "validation").values())
    ):
        raise ValueError("Unexpected or overlapping split")
    return cfg, split, files["development.json"]["exports"], files["manifest.json"]


def freeze(dest: Path, cfg: dict, split: dict, exports: dict) -> None:
    train = load_votes(DEV, split, exports, "train")
    registry = split["primary"]
    cv = cross_validate(train, registry, cfg)
    fit = panel(train, registry, cfg | {"bt_l2": cv["selected"]}, sensitivity=True)
    # All 45 prompts have exactly the same candidate set and prediction vectors.
    prediction = dict(
        prompt_groups=allowed(split, "validation"),
        pairs=list(combinations(registry, 2)),
        policies=fit.pop("predictions"),
    )
    for name, value in zip(FROZEN[:3], (cv, fit, prediction), strict=True):
        save(dest / name, json_bytes(value))
    save(
        dest / "freeze.json",
        json_bytes(
            dict(
                config_sha256=checksum(CONFIG),
                protocol_sha256=checksum(SPEC),
                inputs=cfg["sha256"],
                split_sha256=split["split_sha256"],
                revision=cfg["revision"],
                exports=exports,
                files={name: checksum(dest / name) for name in FROZEN[:3]},
            )
        ),
    )


def verified_predictions(dest: Path, split: dict) -> dict:
    for name in FROZEN:
        path = EVIDENCE / name
        archived = git("show", f"HEAD:{path.relative_to(ROOT)}")
        if path.read_bytes() != archived or (dest / name).read_bytes() != archived:
            raise ValueError("Expected committed prediction freeze")
    receipt = json.loads((dest / "freeze.json").read_bytes())
    prediction = json.loads((dest / "predictions.json").read_bytes())
    if (
        receipt["config_sha256"] != checksum(CONFIG)
        or receipt["protocol_sha256"] != checksum(SPEC)
        or any(checksum(dest / n) != receipt["files"][n] for n in FROZEN[:3])
        or prediction["prompt_groups"] != allowed(split, "validation")
        or prediction["pairs"] != [list(pair) for pair in combinations(split["primary"], 2)]
    ):
        raise ValueError("Frozen prediction integrity failure")
    return prediction["policies"]


def score(dest: Path, cfg: dict, split: dict, exports: dict, manifest: dict) -> None:
    from framebench.modern.datapoint_metrics import evaluate, judge_weights

    policies = verified_predictions(dest, split)
    train = load_votes(DEV, split, exports, "train")
    val = load_votes(DEV, split, exports, "validation")
    base = ROOT / "data/modern-v2/datapoint" / cfg["revision"]
    judges, balanced = judge_weights(base, manifest, split, train, val)
    results = evaluate(val, split, cfg, policies, balanced)
    save(dest / "validation.json", json_bytes(results | {"judge_support": judges}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "score"))
    parser.add_argument("--repeat", action="store_true")
    args = parser.parse_args()
    dest = RUNS / ("repeat" if args.repeat else "first")
    start = time.perf_counter()
    cfg, split, exports, manifest = inputs()
    if args.action == "freeze":
        freeze(dest, cfg, split, exports)
        names = FROZEN
    else:
        score(dest, cfg, split, exports, manifest)
        names = ("validation.json",)
    elapsed = time.perf_counter() - start
    src = ROOT / "src/framebench"
    sources = [
        Path(__file__),
        CONFIG,
        SPEC,
        ROOT / "uv.lock",
        src / "dataset.py",
        src / "development.py",
        src / "baselines.py",
        src / "baseline_evaluation.py",
        *sorted((src / "modern").glob("*.py")),
    ]
    receipt = dict(
        event="datapoint_" + args.action,
        seconds=elapsed,
        mode="offline CPU",
        revision=git("rev-parse", "HEAD").decode().strip(),
        dirty=bool(git("status", "--porcelain")),
        command=[sys.executable.split("/")[-1], *sys.argv],
        seed=cfg["seed"],
        system=platform.platform(),
        python=platform.python_version(),
        packages={n: version(n) for n in ("numpy", "scipy", "matplotlib")},
        duckdb=subprocess.check_output(["duckdb", "--version"], text=True).strip(),
        hashes={str(p.relative_to(ROOT)): checksum(p) for p in sources},
        artifacts={n: checksum(dest / n) for n in names},
        freeze_sha256=checksum(dest / "freeze.json"),
    )
    save(dest / (args.action + "_run.json"), json_bytes(receipt))
    print(
        json.dumps(dict(event=receipt["event"], seconds=elapsed, artifacts=receipt["artifacts"]))
    )


if __name__ == "__main__":
    main()
