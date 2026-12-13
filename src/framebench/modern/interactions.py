"""Fold-local sparse prompt interactions with count-weighted Bradley–Terry logits."""

import hashlib
import json
import os
import subprocess
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.linalg import solve
from scipy.sparse import csr_matrix, hstack, kron
from scipy.special import expit

from framebench.baselines import Model
from framebench.dataset import checksum
from framebench.development import PARTITIONS
from framebench.lexical import Router, Vocabulary
from framebench.modern.preferences import Vote, edges, forecast, require


def prompt_text(root: Path, split: dict, part: str) -> dict[str, str]:
    if part not in PARTITIONS:
        raise ValueError("Development text only")
    ids = sorted(p for p, v in split["assignments"].items() if v["partition"] == part)
    if not ids or any(len(p) != 64 or not all(c in "0123456789abcdef" for c in p) for p in ids):
        raise ValueError("Expected prompt hashes")
    path = root / "data/modern-v2/rapidata" / split["revision"] / "data/pairs/train.parquet"
    if checksum(path) != split["pairs_sha256"]:
        raise ValueError("Wrong source")
    # Only text is projected. DuckDB can skip all columns containing outcomes.
    query = f"""SELECT DISTINCT prompt FROM read_parquet('train.parquet')
              WHERE sha256(prompt) IN {tuple(ids)}"""
    rows = json.loads(
        subprocess.check_output(
            ["duckdb", "-init", os.devnull, "-json", "-c", query], cwd=path.parent
        )
    )
    texts = {hashlib.sha256(r["prompt"].encode()).hexdigest(): r["prompt"] for r in rows}
    if sorted(texts) != ids or len(texts) != len(rows):
        raise ValueError("Unexpected or missing prompt")
    return texts


def objective(logits: np.ndarray, wins: np.ndarray, losses: np.ndarray) -> float:
    return float(wins @ np.logaddexp(0.0, -logits) + losses @ np.logaddexp(0.0, logits))


def optimize(
    design: csr_matrix, counts: np.ndarray, penalty: np.ndarray, cfg: dict
) -> tuple[np.ndarray, dict]:
    wins, other = counts.T
    n = wins + other
    x = np.zeros(len(penalty))

    def value(point: np.ndarray) -> float:
        return objective(design @ point, wins, other) + 0.5 * float(penalty @ point**2)

    for iteration in range(cfg["max_iterations"] + 1):
        q = expit(design @ x)
        grad = design.T @ (n * q - wins) + penalty * x
        norm = float(np.max(np.abs(grad)))
        current = value(x)
        if not np.isfinite([current, norm]).all():
            raise ArithmeticError("Nonfinite fit")
        if norm <= cfg["gradient_tolerance"]:
            return x, dict(iterations=iteration, gradient_inf=norm, objective=current)
        if iteration == cfg["max_iterations"]:
            break
        curvature = (n * q * (1 - q))[:, None]
        h = (design.T @ design.multiply(curvature)).toarray() + np.diag(penalty)
        step = solve(h, grad, assume_a="pos")
        scale = 1.0
        while scale >= 2**-30:
            trial = x - scale * step
            if value(trial) <= current - 1e-4 * scale * float(grad @ step) + 8 * np.spacing(
                current
            ):
                x = trial
                break
            scale /= 2
        else:
            raise ArithmeticError("Newton line search failed")
    raise ArithmeticError("Gradient tolerance unmet")


def fit_interactions(
    rows: list[Vote],
    texts: dict[str, str],
    registry: list[str],
    cfg: dict,
    strength: int | None,
    *,
    equal_clips: bool = False,
) -> tuple[Router, dict]:
    """None means independently refit intercepts using an intercept-only design."""
    require(rows, "train")
    graphs = edges(rows, registry)
    if set(texts) != set(graphs) or registry != sorted(registry):
        raise ValueError("Training prompt membership or registry mismatch")
    if strength is not None and strength <= 0:
        raise ValueError("Positive interaction penalty required")
    vocab = Vocabulary.fit(texts, cfg) if strength is not None else None
    features = vocab.transform(texts)[0] if vocab else csr_matrix((len(texts), 0))
    x = hstack([np.ones((len(texts), 1)), features], format="csr")
    pairs = list(combinations(registry, 2))
    contrasts = np.zeros((len(pairs), len(registry)))
    for j, (a, b) in enumerate(pairs):
        contrasts[j, registry.index(a)] = 1
        contrasts[j, registry.index(b)] = -1
    # One design row per prompt and model edge. Retain clip-specific weights before summing.
    design = kron(x, csr_matrix(contrasts), format="csr")
    average = sum(r.total for r in rows) / len(rows)
    counts = np.zeros((design.shape[0], 2))
    for i, p in enumerate(sorted(texts)):
        for j, pair in enumerate(pairs):
            for r in sorted(graphs[p][pair]):
                factor = average / r.total if equal_clips else 1.0
                counts[i * len(pairs) + j] += factor * np.array([r.wins, r.losses])
    penalty = np.repeat([cfg["bt_l2"]] + [strength] * features.shape[1], len(registry))
    optimum, diagnostics = optimize(design, counts, penalty, cfg)
    coef = optimum.reshape(-1, len(registry)).T
    coef -= coef.mean(axis=0)
    return Router(registry, coef, vocab), diagnostics


def predict(model: Model) -> dict:
    """All probabilities are for the first ID in sorted unordered pairs."""
    probs = [model.predict(a, b)[0][0] for a, b in combinations(model.registry, 2)]
    if not all(0 < q < 1 for q in probs):
        raise ArithmeticError("Invalid probabilities")
    return dict(
        q=probs, selected=None if model.method == "uniform" else forecast(model)["selected"]
    )


def predict_text(router: Router, texts: dict[str, str]) -> dict[str, dict]:
    result = {}
    for p, scores in zip(sorted(texts), router.scores(texts), strict=True):
        strengths = dict(zip(router.generators, scores.tolist(), strict=True))
        result[p] = predict(Model("bradley_terry", "prompt", router.generators, strengths, {}, {}))
    return result
