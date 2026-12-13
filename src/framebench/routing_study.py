"""Verified inputs, fold-local preprocessing, pooled training OOF selection and refit."""

import gzip
import hashlib
import json
import random
import re
import subprocess
import tomllib
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from framebench.baseline_evaluation import row_statistics
from framebench.baselines import weights
from framebench.dataset import checksum, identifier, json_bytes, save
from framebench.development import Edge, enforce_partition, manifest, membership, read_edges
from framebench.lexical import Vocabulary, edge_probabilities, fit_router

PRIOR = Path("reports/evidence/phase3a")
FOLDS = Path("experiments/phase3b/folds.json")
CONFIG = Path("configs/phase3b.toml")
PROTOCOL = Path("docs/phase3b_protocol.md")
METRICS = ("log_loss", "brier", "accuracy")


def git_blob(root: Path, rev: str, path: Path) -> bytes:
    return subprocess.check_output(["git", "show", f"{rev}:{path}"], cwd=root)


def inputs(root: Path) -> tuple[dict, dict, dict, dict]:
    cfg = tomllib.loads((root / CONFIG).read_text())
    prior_cfg_path = Path(cfg["phase3a_config"])
    old = tomllib.loads((root / prior_cfg_path).read_text())
    split = manifest(root, old)
    rev = cfg["phase3a_commit"]
    registered = json.loads(git_blob(root, rev, PRIOR / "reproduction.json"))["artifact_sha256"]
    for name, digest in registered.items():
        path = (
            Path("reports/figures/phase3a") / Path(name).name
            if name.startswith("figures/")
            else PRIOR / name
        )
        if checksum(root / path) != digest:
            raise ValueError(f"changed Phase 3A artifact: {name}")
    prior_fp = json.loads((root / PRIOR / "prefit.json").read_bytes())
    if (
        prior_fp["config_sha256"] != checksum(root / prior_cfg_path)
        or prior_fp["protocol_sha256"] != checksum(root / "docs/phase3a_protocol.md")
        or prior_fp["lock_sha256"]
        != hashlib.sha256(git_blob(root, rev, Path("uv.lock"))).hexdigest()
        or any(checksum(root / path) != digest for path, digest in prior_fp["code_sha256"].items())
    ):
        raise ValueError("Phase 3A dependency, code or protocol fingerprint mismatch")
    if checksum(root / "data/raw" / split["dataset"]["filename"]) != old["dataset_sha256"]:
        raise ValueError("raw snapshot checksum mismatch")
    paths = [
        CONFIG,
        PROTOCOL,
        FOLDS,
        Path("uv.lock"),
        Path("scripts/routing.py"),
        *sorted(p.relative_to(root) for p in (root / "src/framebench").glob("*.py")),
    ]
    fp = {
        "dataset_revision": old["dataset_revision"],
        "dataset_sha256": old["dataset_sha256"],
        "split_sha256": old["split_sha256"],
        "exports": old["export_sha256"],
        "text_sha256": cfg["text_sha256"],
        "phase3a_artifacts": registered,
        "files_sha256": {str(p): checksum(root / p) for p in paths},
    }
    return cfg, old, split, fp


def scoped_text(root: Path, cfg: dict, split: dict, ids: set[str], part: str) -> dict[str, str]:
    if (
        part not in ("train", "validation")
        or not ids
        or any(split["prompts"].get(p, {}).get("partition") != part for p in ids)
    ):
        raise ValueError("text request outside allowed partition")
    data = (root / "data/processed/rewardbench/lineage/prompts.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != cfg["text_sha256"]:
        raise ValueError("prompt ledger checksum mismatch")
    # Authenticate the whole file, decode only individual requested JSON string values.
    value = re.compile(rb'"(?:[^"\\]|\\.)*"')
    output = {}
    for p in sorted(ids):
        key = json.dumps(p).encode() + b":"
        at = data.index(key) + len(key)
        match = value.match(data, at)
        if match is None:
            raise ValueError("malformed prompt text")
        s = json.loads(match[0])
        if identifier("prompt", s) != p:
            raise ValueError("prompt ID differs from original text")
        output[p] = s
    return output


def stats(edges: Sequence[Edge], probs: np.ndarray) -> np.ndarray:
    y = np.array([int(e.label == "B") for e in edges])
    probabilities = np.column_stack((probs, 1 - probs))
    return row_statistics(y, probabilities, probabilities.argmax(axis=1), False)[:, 1:4]


def masses(edges: Sequence[Edge], mode: str) -> np.ndarray:
    return weights([e.prompt for e in edges], [e.group for e in edges], mode)


def coverage(edges: Sequence[Edge]) -> dict:
    return {
        **membership(edges),
        "generator_counts": dict(Counter(g for e in edges for g in (e.a, e.b))),
        "pair_counts": dict(Counter(e.a + "|" + e.b for e in edges)),
    }


def grouped_folds(edges: Sequence[Edge], seed: int, nfolds: int) -> dict[str, int]:
    enforce_partition(edges, "train")
    owners = {e.prompt: e.group for e in edges}
    if any(owners[e.prompt] != e.group for e in edges):
        raise ValueError("prompt crosses fold groups")
    size = Counter(owners.values())
    groups = sorted(size)
    if len(groups) < nfolds:
        raise ValueError("insufficient training groups")
    random.Random(seed).shuffle(groups)
    groups.sort(key=size.__getitem__, reverse=True)
    return {g: i % nfolds for i, g in enumerate(groups)}


def subset(texts: Mapping[str, str], edges: Sequence[Edge]) -> dict[str, str]:
    return {p: texts[p] for p in sorted({e.prompt for e in edges})}


def compressed_lines(path: Path, rows: Sequence[dict]) -> None:
    save(path, gzip.compress(b"".join(json_bytes(r) for r in rows), mtime=0))


def train(root: Path, out: Path) -> None:
    cfg, old, split, fp = inputs(root)
    rows = read_edges(root, old, "train")
    edges = [e for e in rows if e.label in ("A", "B")]
    previous = json.loads((root / PRIOR / "fit.json").read_bytes())
    if membership(edges) != previous["train"]["binary"]:
        raise ValueError("training endpoint differs from Phase 3A")
    folds = grouped_folds(rows, cfg["fold_seed"], cfg["folds"])
    frozen = json.loads((root / FOLDS).read_bytes())
    if frozen != {"groups": folds, "seed": cfg["fold_seed"], "split_sha256": old["split_sha256"]}:
        raise ValueError("registered fold membership differs")
    texts = scoped_text(root, cfg, split, {e.prompt for e in edges}, "train")
    grid = [(family, lam) for family in ("lexical", "identity") for lam in cfg["penalties"]]
    oof = {key: np.full(len(edges), np.nan) for key in grid}
    diagnostics = []
    for fold in range(cfg["folds"]):
        hold = [i for i, e in enumerate(edges) if folds[e.group] == fold]
        fit = [e for e in edges if folds[e.group] != fold]
        valid = [edges[i] for i in hold]
        texts_fit, texts_hold = subset(texts, fit), subset(texts, valid)
        vocab = Vocabulary.fit(texts_fit, cfg)
        record = {
            "fold": fold,
            "train": coverage(fit),
            "held": coverage(valid),
            "held_text": vocab.transform(texts_hold)[1],
            "fits": [],
        }
        for family, lam in grid:
            model, opt = fit_router(
                fit, texts_fit, vocab if family == "lexical" else None, lam, cfg
            )
            oof[family, lam][hold] = edge_probabilities(valid, texts_hold, model)
            record["fits"].append({"family": family, **opt})
        diagnostics.append(record)
    mass = masses(edges, cfg["primary_weighting"])
    candidates = []
    for (family, lam), probabilities in oof.items():
        scores = np.average(stats(edges, probabilities), axis=0, weights=mass)
        candidates.append(
            {"family": family, "penalty": lam, **dict(zip(METRICS, scores, strict=True))}
        )
    chosen = {
        family: min(
            (r for r in candidates if r["family"] == family),
            key=lambda r: (-r["accuracy"], r["log_loss"], -r["penalty"]),
        )["penalty"]
        for family in ("identity", "lexical")
    }
    save(
        out / "cv.json",
        json_bytes({"selected": chosen, "candidates": candidates, "folds": diagnostics}),
    )
    predictions = [
        {
            "partition": "train",
            "fold": folds[e.group],
            "prompt": e.prompt,
            "group": e.group,
            "a": e.a,
            "b": e.b,
            "comparison": e.comparison,
            "overall": e.label,
            "p_a": {f"{fam}:{lam:g}": arr[i] for (fam, lam), arr in oof.items()},
        }
        for i, e in enumerate(edges)
    ]
    compressed_lines(out / "oof_predictions.jsonl.gz", predictions)
    vocab = Vocabulary.fit(texts, cfg)
    fitted = {}
    for family, lam in chosen.items():
        model, opt = fit_router(edges, texts, vocab if family == "lexical" else None, lam, cfg)
        if model.generators != previous["registry"]:
            raise ValueError("training registry differs")
        fitted[family] = {"model": model.serialize(), "optimization": opt}
    fit = {
        "models": fitted,
        "training": coverage(edges),
        "training_text": vocab.transform(texts)[1],
        "fingerprints": fp,
        "cv_sha256": checksum(out / "cv.json"),
        "oof_sha256": checksum(out / "oof_predictions.jsonl.gz"),
    }
    save(out / "fit.json.gz", gzip.compress(json_bytes(fit), mtime=0))
