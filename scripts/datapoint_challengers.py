"""Datapoint 6F. Freeze uses training votes and development inputs only."""

import argparse
import json
import os
import platform
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import datapoint_baselines as baseline
import numpy as np

from framebench.dataset import checksum, json_bytes, save
from framebench.modern.challengers import KINDS, Inputs, candidate, controls, infer, tune
from framebench.modern.datapoint_baselines import load_votes
from framebench.modern.datapoint_export import allowed
from framebench.modern.minilm import acquire_encoder

ROOT = baseline.ROOT
RUNS = ROOT / "experiments/runs/modern-v2/datapoint-challengers"
EVIDENCE = baseline.ARCHIVE / "challengers"
CONFIG = ROOT / "configs/modern-v2/datapoint_challengers.toml"
PROTOCOL = ROOT / "docs/modern-v2/phase6f.md"
PIN = ROOT / "configs/modern-v2/minilm.json"
ENV = ROOT / "research/semantic"
CACHE = ROOT / "data/modern-v2/minilm"
FROZEN = ("freeze.json", "predictions.json", "cv.json", "encoder.json", "features.json")


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def check(path: Path, expected: str) -> None:
    if checksum(path) != expected:
        raise ValueError(f"Unexpected digest for {path.name}")


def check_inputs() -> tuple[dict, dict, dict, dict]:
    extra = tomllib.loads(CONFIG.read_text())
    for path, name in [
        (baseline.CONFIG, "baseline_config"),
        (PIN, "encoder_pin"),
        (ENV / "uv.lock", "semantic_lock"),
        (baseline.EVIDENCE / "manifest.json", "baseline_manifest"),
    ]:
        check(path, extra[name])
    cfg, split, exports, manifest = baseline.inputs()
    return cfg | extra, split, exports, manifest


def encode(split: dict, exports: dict, dest: Path) -> tuple[dict, dict]:
    pin = read(PIN)
    receipt = acquire_encoder(CACHE, pin)
    save(dest / "encoder.json", json_bytes(receipt))
    inputs = {}
    stats = {}
    for part in ("train", "validation"):
        ids = sorted(allowed(split, part))
        path = baseline.DEV / f"{part}_inputs.json"
        check(path, exports[part]["texts_sha256"])
        source = json.loads(path.read_bytes())
        texts = {r["prompt_id"]: r["prompt"] for r in source}
        if (
            sorted(texts) != ids
            or len(source) != len(ids)
            or any(not t.strip() for t in texts.values())
        ):
            raise ValueError("Invalid prompt projection")
        payload = subprocess.check_output(
            [ENV / ".venv/bin/python", ENV / "encode.py", CACHE / pin["revision"]],
            env=os.environ
            | {"HF_HUB_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false", "OMP_NUM_THREADS": "1"},
            input=json_bytes([texts[p] for p in ids]),
        )
        data = json.loads(payload)
        if data["unexpected_keys"]:
            raise ValueError("Unexpected checkpoint tensors")
        lengths = np.array(data["lengths"])
        vectors = np.array(data["vectors"])
        if vectors.shape != (len(ids), 384) or lengths.shape != (len(ids),):
            raise ValueError("Encoder shape mismatch")
        stats[part] = dict(
            prompts=len(ids),
            truncated=int((lengths > 256).sum()),
            max_tokens=int(lengths.max()),
            median_tokens=float(np.median(lengths)),
            max_norm_error=float(np.max(abs(np.linalg.norm(vectors, axis=1) - 1))),
            synthetic_tokens=data["synthetic_length"],
        )
        inputs[part] = Inputs(texts, dict(zip(ids, data["vectors"], strict=True)))
    save(dest / "private_vectors.json", json_bytes({k: v.vectors for k, v in inputs.items()}))
    return inputs, stats


def freeze(dest: Path, cfg: dict, split: dict, exports: dict) -> None:
    reg = split["primary"]
    # Refit 6E with the original grid and compare all four archive files.
    baseline.freeze(dest / "controls", baseline.inputs()[0], split, exports)
    ref = baseline.verified_predictions(dest / "controls", split)
    train = load_votes(baseline.DEV, split, exports, "train")
    data, stats = encode(split, exports, dest)
    cv = tune(train, data["train"], reg, cfg, read(dest / "controls/cv.json"))
    save(dest / "cv.json", json_bytes(cv))
    policies = {p: controls(ref) for p in sorted(allowed(split, "validation"))}
    models = {}
    for kind in KINDS:
        selected = cv["results"][kind]["selected"]
        models[kind], pred, stats[kind] = candidate(
            train, data["train"], data["validation"], reg, cfg, kind, [selected], ref, final=True
        )
        for p in policies:
            policies[p].update(pred[p])
    save(dest / "private_models.json", json_bytes(models))
    for model in read(dest / "private_models.json").values():
        replay = infer(model, data["validation"])
        for p, entries in replay.items():
            if any(record != policies[p][k] for k, record in entries.items()):
                raise ValueError("Serialized prediction drift")
    save(dest / "features.json", json_bytes(stats))
    save(
        dest / "predictions.json",
        json_bytes(
            dict(
                groups=allowed(split, "validation"),
                pairs=read(dest / "controls/predictions.json")["pairs"],
                policies=policies,
            )
        ),
    )
    names = [*FROZEN[1:], "private_models.json", "private_vectors.json"]
    save(
        dest / "freeze.json",
        json_bytes(
            dict(
                files={n: checksum(dest / n) for n in names},
                revision=split["revision"],
                split=split["split_sha256"],
                config=checksum(CONFIG),
                protocol=checksum(PROTOCOL),
                exports=exports,
                baseline=checksum(dest / "controls/freeze.json"),
                seed=cfg["seed"],
                nominee=cv["nominee"],
            )
        ),
    )


def verify(dest: Path, split: dict) -> dict:
    for n in FROZEN:
        path = EVIDENCE / n
        locked = baseline.git("show", f"HEAD:{path.relative_to(ROOT)}")
        if locked != path.read_bytes() or (dest / n).read_bytes() != locked:
            raise ValueError("Require exact committed freeze before validation")
    receipt = read(dest / "freeze.json")
    for key, path in [
        ("config", CONFIG),
        ("protocol", PROTOCOL),
        ("baseline", dest / "controls/freeze.json"),
    ]:
        check(path, receipt[key])
    for n, digest in receipt["files"].items():
        check(dest / n, digest)
    pred = read(dest / "predictions.json")
    if (
        pred["groups"] != allowed(split, "validation")
        or pred["groups"].keys() != pred["policies"].keys()
        or pred["pairs"] != read(dest / "controls/predictions.json")["pairs"]
    ):
        raise ValueError("Unexpected evaluation population")
    return pred["policies"]


def score(dest: Path, cfg: dict, split: dict, exports: dict, manifest: dict) -> None:
    from framebench.modern.challenger_eval import evaluate
    from framebench.modern.datapoint_metrics import judge_weights

    predictions = verify(dest, split)
    baseline.score(dest / "controls", baseline.inputs()[0], split, exports, manifest)
    path = dest / "controls/validation.json"
    check(path, read(baseline.EVIDENCE / "manifest.json")["reproduction"]["validation.json"])
    train = load_votes(baseline.DEV, split, exports, "train")
    val = load_votes(baseline.DEV, split, exports, "validation")
    judges, weighted = judge_weights(
        ROOT / "data/modern-v2/datapoint" / cfg["revision"], manifest, split, train, val
    )
    results = evaluate(
        val,
        split,
        cfg,
        predictions,
        weighted,
        read(dest / "cv.json"),
        read(dest / "private_vectors.json")["validation"],
        read(path),
    )
    save(dest / "validation.json", json_bytes(results | dict(judge_support=judges)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "score"))
    parser.add_argument("--repeat", action="store_true")
    args = parser.parse_args()
    dest = RUNS / ("repeat" if args.repeat else "first")
    start = time.perf_counter()
    cfg, split, exports, manifest = check_inputs()
    if args.action == "freeze":
        freeze(dest, cfg, split, exports)
        names = FROZEN
    else:
        score(dest, cfg, split, exports, manifest)
        names = ("validation.json",)
    runtime = time.perf_counter() - start
    hashes = {n: checksum(dest / n) for n in names}
    files = [
        Path(__file__),
        ENV / "encode.py",
        ENV / "uv.lock",
        ROOT / "uv.lock",
        PIN,
        CONFIG,
        PROTOCOL,
        Path(baseline.__file__),
        *sorted((ROOT / "src/framebench/modern").glob("*.py")),
        *(
            ROOT / "src/framebench" / n
            for n in ("lexical.py", "baselines.py", "baseline_evaluation.py", "dataset.py")
        ),
    ]
    receipt = dict(
        mode="offline CPU",
        event="datapoint_" + args.action,
        seconds=runtime,
        command=sys.argv,
        revision=baseline.git("rev-parse", "HEAD").decode().strip(),
        dirty=bool(baseline.git("status", "--porcelain")),
        python=platform.python_version(),
        system=platform.platform(),
        seed=cfg["seed"],
        artifacts=hashes,
        sources={str(p.relative_to(ROOT)): checksum(p) for p in files},
    )
    save(dest / (args.action + "_run.json"), json_bytes(receipt))
    print(json.dumps(dict(event=receipt["event"], seconds=runtime, files=hashes)))


if __name__ == "__main__":
    main()
