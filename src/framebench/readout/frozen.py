"""Authenticate the archived predictors and generate label-free matchup grids."""

import gzip
import hashlib
import json
import re
import subprocess
import tomllib
from dataclasses import dataclass
from importlib.metadata import version
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.special import expit

from framebench.baselines import Model
from framebench.dataset import checksum, identifier, json_bytes, save
from framebench.development import manifest
from framebench.lexical import Router
from framebench.routing_study import git_blob

REGISTERED = "3d1d83c794f6dda95f315a8f0b850d0ec8aeb02c"
ARCHIVE = Path("reports/evidence/phase3c")
A = Path("reports/evidence/phase3a")
B = Path("reports/evidence/phase3b")
LINEAGE = Path("data/processed/rewardbench/lineage")
INPUTS = ARCHIVE / "inputs.json"
CHECK = ARCHIVE / "validation_check.json"
SEAL = ARCHIVE / "prediction_freeze.json"
GRID = ARCHIVE / "test_predictions.json.gz"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_json(path: Path) -> dict:
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def registered(root: Path, rev: str, path: Path) -> str:
    expected = digest(git_blob(root, rev, path))
    if checksum(root / path) != expected:
        raise ValueError(f"local file differs from committed {rev}: {path}")
    return expected


def persist(root: Path, path: Path, data: bytes) -> None:
    """Keep existing evidence on a retry, and fail on divergent content."""
    if (root / path).exists():
        if (root / path).read_bytes() != data:
            raise ValueError(f"divergent replay, preserving {path}")
    else:
        save(root / path, data)


@dataclass
class Frozen:
    cfg: dict
    split: dict
    lexical: Router
    identity: Router
    h2h: Model
    bt: Model
    inventory: dict

    def owners(self, part: str) -> dict[str, str]:
        if part not in ("validation", "test"):
            raise ValueError("unsupported readout partition")
        return {p: v["group"] for p, v in self.split["prompts"].items() if v["partition"] == part}


def load(root: Path) -> Frozen:
    reg_files = [
        Path("configs/phase3c.toml"),
        Path("docs/phase3c_protocol.md"),
        ARCHIVE / "clean_phase3b_replay.json",
    ]
    hashes = {str(p): registered(root, REGISTERED, p) for p in reg_files}
    cfg = tomllib.loads((root / reg_files[0]).read_text())
    rev = cfg["phase3b_commit"]
    replay = file_json(root / reg_files[-1])
    if replay["run"]["git_head"] != rev or replay["run"]["dirty"]:
        raise ValueError("expected clean committed Phase 3B replay")
    source = file_json(root / "reports/evidence/provenance.json")
    base = tomllib.loads((root / "configs/baselines.toml").read_text())
    split = manifest(root, base)
    for p in [
        A / "fit.json",
        B / "fit.json.gz",
        B / "validation_predictions.jsonl.gz",
        B / "validation_selections.json",
        B / "results.json",
        Path("configs/baselines.toml"),
        Path("reports/evidence/provenance.json"),
        Path("experiments/rewardbench-v1/split.json"),
    ]:
        hashes[str(p)] = registered(root, rev, p)
    for name, h in replay["files_sha256"].items():
        if checksum(root / name) != h:
            raise ValueError(f"changed original implementation or lock: {name}")
        hashes[name] = h
    if (
        hashes[str(A / "fit.json")] != cfg["phase3a_fit_sha256"]
        or hashes[str(B / "fit.json.gz")] != cfg["phase3b_fit_sha256"]
    ):
        raise ValueError("fit artifact differs from registered digest")
    if checksum(root / "data/raw" / source["source"]["filename"]) != base["dataset_sha256"]:
        raise ValueError("raw checksum mismatch")
    versions = {k: version(k) for k in replay["run"]["versions"]}
    if versions != replay["run"]["versions"]:
        raise ValueError("readout dependency versions differ from verified replay")
    code = [*sorted((root / "src/framebench/readout").glob("*.py")), root / "scripts/readout.py"]
    hashes.update({str(p.relative_to(root)): checksum(p) for p in code})
    f, b = file_json(root / B / "fit.json.gz"), file_json(root / A / "fit.json")
    records = f["models"]
    routers = [Router.restore(records[k]["model"]) for k in ("lexical", "identity")]
    h2h, bt = (Model(**b["models"][k]) for k in ("head_to_head", "bradley_terry"))
    generators = routers[0].generators
    if (
        b["fixed"]["selections"]["training_utility"] != cfg["fixed"]
        or any(records[k]["optimization"]["penalty"] != cfg[k + "_lambda"] for k in records)
        or any(
            v != generators
            for v in [sorted(set(generators)), routers[1].generators, h2h.registry, bt.registry]
        )
        or len(generators) != cfg["generators"]
    ):
        raise ValueError("unregistered candidate mapping, policy or penalty")
    vocab = records["lexical"]["model"]["vocabulary"]
    inventory = {
        "protocol_commit": REGISTERED,
        "original_implementation": rev,
        "files_sha256": hashes,
        "dataset": source["source"],
        "split_sha256": base["split_sha256"],
        "lineage_sha256": source["lineage_sha256"],
        "registry": generators,
        "registry_sha256": digest(json_bytes(generators)),
        "vocabulary_sha256": digest(json_bytes(vocab["names"])),
        "idf_sha256": digest(json_bytes(vocab["idf"])),
        "token_pattern": vocab["pattern"],
        "model_sha256": {k: digest(json_bytes(r["model"])) for k, r in records.items()}
        | {k: digest(json_bytes(b["models"][k])) for k in ("head_to_head", "bradley_terry")},
        "fixed": cfg["fixed"],
        "versions": versions,
        "bootstrap_seed": cfg["bootstrap_seed"],
        "bootstrap_replicates": cfg["bootstrap_replicates"],
    }
    frozen = Frozen(cfg, split, *routers, h2h, bt, inventory)
    owners = frozen.owners("test")
    if (len(owners), len(set(owners.values()))) != (cfg["input_prompts"], cfg["input_groups"]):
        raise ValueError("unexpected reserved membership")
    inventory["reserved_membership_sha256"] = digest(json_bytes(owners))
    return frozen


def prompt_view(root: Path, frozen: Frozen, part: str) -> dict[str, str]:
    owners = frozen.owners(part)
    blob = (root / LINEAGE / "prompts.json").read_bytes()
    if digest(blob) != frozen.inventory["lineage_sha256"]["prompts.json"]:
        raise ValueError("changed prompt ledger")
    value = re.compile(rb'"(?:[^"\\]|\\.)*"')
    texts = {}
    for p in sorted(owners):
        key = json.dumps(p).encode() + b":"
        match = value.match(blob, blob.index(key) + len(key))
        if match is None or identifier("prompt", text := json.loads(match[0])) != p:
            raise ValueError("invalid label-free input identity")
        texts[p] = text
    return texts


def predict(f: Frozen, texts: dict[str, str], part: str) -> dict:
    owners = f.owners(part)
    if texts.keys() != owners.keys():
        raise ValueError("incomplete or foreign input prompt")
    registry = f.lexical.generators
    pairs = list(combinations(registry, 2))
    references = {
        n: np.array([m.predict(a, b)[0][0] for a, b in pairs])
        for n, m in [("head_to_head", f.h2h), ("bradley_terry", f.bt)]
    }
    h2h_scores = {
        g: np.mean([f.h2h.predict(g, h)[0][0] for h in registry if h != g]) for g in registry
    }
    matrices = {
        "lexical": f.lexical.scores(texts),
        "identity": f.identity.scores(texts),
        "zero_text": f.lexical.scores(texts, zero=True),
    }
    arms = {g: i for i, g in enumerate(registry)}
    out = {}
    for i, p in enumerate(sorted(texts)):
        scores = {k: v[i].tolist() for k, v in matrices.items()} | {
            "bradley_terry": [f.bt.scores[g] for g in registry],
            "head_to_head": [float(h2h_scores[g]) for g in registry],
        }
        ranks = {k: sorted(registry, key=lambda g: (-v[arms[g]], g)) for k, v in scores.items()}
        probs = {
            k: expit([s[arms[a]] - s[arms[b]] for a, b in pairs]).tolist()
            for k, s in scores.items()
            if k in matrices
        }
        out[p] = {
            "group": owners[p],
            "scores": scores,
            "rankings": ranks,
            "selected": {k: v[0] for k, v in ranks.items()} | {"fixed": f.cfg["fixed"]},
            "p_a": probs | {k: v.tolist() for k, v in references.items()},
        }
    return {
        "partition": part,
        "registry": registry,
        "pairs": pairs,
        "prompts": out,
        "input_manifest_sha256": digest(json_bytes(f.inventory)),
    }


def require_preflight(root: Path, f: Frozen) -> None:
    for path in (INPUTS, CHECK):
        registered(root, "HEAD", path)
    if file_json(root / INPUTS) != f.inventory or file_json(root / CHECK)[
        "input_manifest_sha256"
    ] != digest(json_bytes(f.inventory)):
        raise ValueError("failed development preflight binding")


def freeze(root: Path, f: Frozen) -> None:
    require_preflight(root, f)
    pred = predict(f, prompt_view(root, f, "test"), "test")
    data = gzip.compress(json_bytes(pred), mtime=0)
    persist(root, GRID, data)
    persist(
        root,
        SEAL,
        json_bytes(
            {
                "input_manifest_sha256": pred["input_manifest_sha256"],
                "prediction_sha256": digest(data),
                "partition": "test",
                "prompts": len(pred["prompts"]),
                "groups": len(set(f.owners("test").values())),
                "matchups_per_prompt": len(pred["pairs"]),
                "conditional_predictions_per_model": len(pred["pairs"]) * len(pred["prompts"]),
                "source_commit": subprocess.check_output(
                    ["git", "log", "-1", "--format=%H", "--", str(INPUTS)], cwd=root, text=True
                ).strip(),
            }
        ),
    )


def open_frozen_grid(root: Path, f: Frozen) -> dict:
    require_preflight(root, f)
    registered(root, "HEAD", SEAL)
    h = registered(root, "HEAD", GRID)
    seal = file_json(root / SEAL)
    if seal["prediction_sha256"] != h or seal["input_manifest_sha256"] != digest(
        json_bytes(f.inventory)
    ):
        raise ValueError("prediction freeze differs from registered inputs")
    return file_json(root / GRID)
