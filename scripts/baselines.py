"""Prepare, fit, query or evaluate the frozen identity-only baselines."""

import argparse
import gzip
import json
import platform
import subprocess
import sys
import tomllib
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from framebench.baseline_evaluation import evaluate_pairs, evaluate_slates
from framebench.baselines import BINARY, THREE, Model, decision, fit_models, fixed_selections
from framebench.dataset import checksum, json_bytes, save
from framebench.development import (
    CLASSES,
    complete_slates,
    manifest,
    population,
    prepare_export,
    read_edges,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/baselines.toml"


def fingerprints(cfg: dict) -> dict:
    code = [Path(__file__), *(ROOT / "src/framebench").glob("*.py")]
    return {
        "dataset_revision": cfg["dataset_revision"],
        "dataset_sha256": cfg["dataset_sha256"],
        "split_sha256": cfg["split_sha256"],
        "exports": cfg["export_sha256"],
        "config_sha256": checksum(CONFIG),
        "protocol_sha256": checksum(ROOT / "docs/phase3a_protocol.md"),
        "lock_sha256": checksum(ROOT / "uv.lock"),
        "code_sha256": {str(p.relative_to(ROOT)): checksum(p) for p in sorted(code)},
    }


def fit(cfg: dict, out: Path) -> dict:
    inputs = fingerprints(cfg)
    save(out / "prefit.json", json_bytes(inputs))
    train = read_edges(ROOT, cfg, "train")
    registry = manifest(ROOT, cfg)["coverage"]["train"]["models"]
    primary = fit_models(train, cfg, cfg["primary_fit_weighting"])
    sensitivity = fit_models(train, cfg, cfg["sensitivity_fit_weighting"], binary_only=True)
    models = primary | {
        name + "_group_fit": sensitivity[name] for name in ("head_to_head", "bradley_terry")
    }
    result = {
        "fingerprints": inputs,
        "registry": registry,
        "train": population(train),
        "models": {k: asdict(v) for k, v in models.items()},
        "fixed": fixed_selections(train, registry, primary),
    }
    save(out / "fit.json", json_bytes(result))
    return result


def evaluate(cfg: dict, out: Path, fitted: dict, figures: bool) -> dict:
    if fitted["fingerprints"] != fingerprints(cfg):
        raise ValueError("fit provenance differs from experiment inputs")
    val = read_edges(ROOT, cfg, "validation")
    models = {k: Model(**v) for k, v in fitted["models"].items()}
    predictions = {
        e.comparison: {
            "partition": "validation",
            "prompt": e.prompt,
            "group": e.group,
            "comparison": e.comparison,
            "a": e.a,
            "b": e.b,
            "overall": e.label,
            "predictions": {},
        }
        for e in val
        if e.label in CLASSES
    }
    bnames = (*BINARY, "head_to_head_group_fit", "bradley_terry_group_fit")
    binary = evaluate_pairs(val, {k: models[k] for k in bnames}, 2, cfg, predictions)
    three = evaluate_pairs(val, {THREE: models[THREE]}, 3, cfg, predictions)
    slates = evaluate_slates(val, fitted["registry"], fitted["fixed"], cfg)
    summary = {
        "train": fitted["train"],
        "validation": population(val),
        "binary": binary,
        "three_class": three,
        "slates": slates,
        "fit_sha256": checksum(out / "fit.json"),
        "bootstrap": {"seed": cfg["bootstrap_seed"], "replicates": cfg["bootstrap_replicates"]},
    }
    save(out / "results.json", json_bytes(summary))
    raw = b"".join(json_bytes(predictions[k]) for k in sorted(predictions))
    save(out / "validation_predictions.jsonl.gz", gzip.compress(raw, mtime=0))
    if figures:
        from framebench.baseline_figures import render

        render(summary, out / "figures")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["prepare", "account", "fit", "predict", "evaluate", "run"]
    )
    parser.add_argument("--out", type=Path, default=ROOT / "experiments/runs/phase3a")
    parser.add_argument("--model", default="bradley_terry")
    parser.add_argument("--candidates", nargs=2)
    parser.add_argument("--figures", action="store_true")
    args = parser.parse_args()
    cfg = tomllib.loads(CONFIG.read_text())
    start = perf_counter()
    try:
        if args.command == "prepare":
            print(json.dumps(prepare_export(ROOT, cfg)))
            return
        if args.command == "account":
            reg = manifest(ROOT, cfg)["coverage"]["train"]["models"]
            counts = {}
            for part in ("train", "validation"):
                rows = read_edges(ROOT, cfg, part)
                slates = complete_slates(rows, reg)
                counts[part] = population(rows) | {
                    "slates": len(slates),
                    "slate_groups": len({r.group for r in rows if r.prompt in slates}),
                }
            print(json.dumps(counts))
            return
        if args.command in ("fit", "run"):
            fitted = fit(cfg, args.out)
        else:
            fitted = json.loads((args.out / "fit.json").read_bytes())
        if args.command == "predict":
            if not args.candidates:
                raise ValueError("supply two generator names with --candidates")
            model = Model(**fitted["models"][args.model])
            a, b = args.candidates
            p, source = model.predict(a, b)
            print(
                json.dumps(
                    {
                        "candidates": [a, b],
                        "probabilities": p,
                        "source": source,
                        "decision": decision(a, b, p),
                    }
                )
            )
            return
        if args.command in ("evaluate", "run"):
            evaluate(cfg, args.out, fitted, args.figures)
        elapsed = perf_counter() - start
        receipt = {
            "mode": "offline preference replay",
            "command": sys.argv[1:],
            "runtime_seconds": elapsed,
            "python": platform.python_version(),
            "machine": platform.machine(),
            "system": platform.system(),
            "numpy": version("numpy"),
            "matplotlib": version("matplotlib") if args.figures else None,
            "git_revision": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip(),
            "git_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
            "fingerprints": fitted["fingerprints"],
        }
        save(args.out / f"{args.command}_receipt.json", json_bytes(receipt))
        print(
            json.dumps(
                {"event": args.command, "seconds": elapsed, "fit": checksum(args.out / "fit.json")}
            )
        )
    except (ValueError, ArithmeticError, KeyError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
