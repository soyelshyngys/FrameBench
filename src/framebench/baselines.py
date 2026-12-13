"""Training-only generator-identity models. Predictions accept exactly two names."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from math import exp, log

import numpy as np

from framebench.development import CLASSES, Edge, complete_slates, enforce_partition

BINARY = ("uniform", "global", "head_to_head", "bradley_terry")
THREE = "three_class"


def weights(prompts: Sequence[str], groups: Sequence[str], mode: str) -> np.ndarray:
    """Unnormalized population mass. Normalize on each fit or metric sample."""
    if len(prompts) != len(groups) or not prompts:
        raise ValueError("empty or misaligned population")
    if mode == "row":
        return np.ones(len(prompts))
    counts = Counter(prompts)
    result = np.array([1 / counts[p] for p in prompts])
    if mode == "group":
        owners = dict(zip(prompts, groups, strict=True))
        if any(owners[p] != g for p, g in zip(prompts, groups, strict=True)):
            raise ValueError("prompt spans groups")
        per_group = Counter(owners.values())
        result /= np.array([per_group[g] for g in groups])
    elif mode != "prompt":
        raise ValueError(f"unknown weighting {mode}")
    return result


def sigmoid(x: float) -> float:
    return exp(-float(np.logaddexp(0.0, -x)))


@dataclass
class Model:
    method: str
    weighting: str
    registry: list[str]
    scores: dict[str, float]
    # Nested mapping avoids delimiter assumptions about generator names.
    pairs: dict[str, dict[str, list[float]]]
    diagnostics: dict

    def predict(self, a: str, b: str) -> tuple[tuple[float, ...], str]:
        if a == b or a not in self.registry or b not in self.registry:
            raise ValueError("unsupported generator or self-match")
        left, right = sorted((a, b))
        entry = self.pairs.get(left, {}).get(right)
        source = self.method
        if self.method == "uniform":
            probs = (0.5, 0.5)
        elif entry is not None:
            probs = tuple(entry)
        elif self.method == THREE:
            raise ValueError("unsupported unobserved three-class matchup")
        else:
            if left not in self.scores or right not in self.scores:
                raise ValueError("insufficient decisive training support")
            delta = self.scores[left] - self.scores[right]
            probs = (sigmoid(delta), sigmoid(-delta))
            if self.method == "head_to_head":
                source = "global_fallback"
        if a != left:
            probs = (probs[1], probs[0], *probs[2:])
        return probs, source


def decision(a: str, b: str, probs: Sequence[float]) -> str:
    if len(probs) == 3 and probs[2] == max(probs):
        return "same"
    if probs[0] == probs[1]:
        return "A" if a < b else "B"
    return "A" if probs[0] > probs[1] else "B"


def fit_bt(counts: dict[tuple[str, str], np.ndarray], cfg: dict) -> tuple[dict, dict]:
    names = sorted({m for pair in counts for m in pair})
    reached = {names[0]} if names else set()
    for _ in names:
        for a, b in counts:
            if a in reached or b in reached:
                reached.update((a, b))
    if len(names) < 2 or reached != set(names):
        raise ValueError("Bradley–Terry requires a connected decisive training graph")
    design = np.zeros((len(counts), len(names)))
    wins = []
    losses = []
    for i, ((a, b), v) in enumerate(sorted(counts.items())):
        design[i, names.index(a)] = 1.0
        design[i, names.index(b)] = -1.0
        wins.append(v[0])
        losses.append(v[1])
    win_mass, loss_mass = np.array(wins), np.array(losses)
    penalty = cfg["bt_l2"]
    if penalty <= 0:
        raise ValueError("positive penalty required")

    def objective(scores: np.ndarray) -> float:
        d = design @ scores
        return float(
            win_mass @ np.logaddexp(0.0, -d)
            + loss_mass @ np.logaddexp(0.0, d)
            + penalty * (scores @ scores) / 2
        )

    scores = np.zeros(len(names))
    for iteration in range(cfg["bt_max_iterations"] + 1):
        p = np.exp(-np.logaddexp(0.0, -(design @ scores)))
        grad = design.T @ ((win_mass + loss_mass) * p - win_mass) + penalty * scores
        norm = float(np.max(np.abs(grad)))
        if norm <= cfg["bt_gradient_tolerance"]:
            scores -= scores.mean()
            return dict(zip(names, scores.tolist(), strict=True)), {
                "iterations": iteration,
                "gradient_inf": norm,
                "objective": objective(scores),
                "converged": True,
                "l2": penalty,
            }
        hessian = design.T @ (
            ((win_mass + loss_mass) * p * (1 - p))[:, None] * design
        ) + penalty * np.eye(len(names))
        step = np.linalg.solve(hessian, grad)
        old = objective(scores)
        scale = 1.0
        while scale >= 2**-30:
            trial = scores - scale * step
            # Account for rounding at a nearly stationary point.
            if objective(trial) <= old - 1e-4 * scale * float(grad @ step) + 4 * np.spacing(old):
                scores = trial
                break
            scale /= 2
        else:
            raise ArithmeticError("Bradley–Terry line search failed")
    raise ArithmeticError("Bradley–Terry failed convergence check")


def fit_models(
    edges: Sequence[Edge], cfg: dict, mode: str, *, binary_only: bool = False
) -> dict[str, Model]:
    enforce_partition(edges, "train")
    models = {}
    for nclass in (2,) if binary_only else (2, 3):
        subset = [e for e in edges if e.label in CLASSES[:nclass]]
        mass = weights([e.prompt for e in subset], [e.group for e in subset], mode)
        mass *= len(subset) / mass.sum()
        counts: dict[tuple[str, str], np.ndarray] = {}
        for e, v in zip(subset, mass, strict=True):
            if e.a >= e.b:
                raise ValueError("expected canonical generators")
            pair = counts.setdefault((e.a, e.b), np.zeros(nclass))
            pair[CLASSES.index(e.label)] += v
        names = sorted({m for ab in counts for m in ab})
        prior = cfg["beta_pseudocount" if nclass == 2 else "dirichlet_pseudocount"]
        if prior <= 0:
            raise ValueError("positive smoothing required")
        pairs: dict[str, dict[str, list[float]]] = defaultdict(dict)
        for (a, b), c in counts.items():
            pairs[a][b] = ((c + prior) / (c.sum() + nclass * prior)).tolist()
        info = {"eligible": len(subset), "fitting_mass": float(mass.sum()), "pseudocount": prior}
        if nclass == 3:
            models[THREE] = Model(THREE, mode, names, {}, dict(pairs), info)
            continue
        tallies = {m: np.zeros(2) for m in names}
        for (a, b), c in counts.items():
            tallies[a] += c
            tallies[b] += c[::-1]
        scores = {m: log((v[0] + prior) / (v[1] + prior)) for m, v in tallies.items()}
        models["uniform"] = Model("uniform", mode, names, {}, {}, {})
        models["global"] = Model("global", mode, names, scores, {}, info)
        models["head_to_head"] = Model("head_to_head", mode, names, scores, dict(pairs), info)
        bt, diagnostics = fit_bt(counts, cfg)
        models["bradley_terry"] = Model("bradley_terry", mode, names, bt, {}, diagnostics)
    return models


def choose(scores: dict[str, float]) -> str:
    if not scores:
        raise ValueError("no supported generator")
    return min(scores, key=lambda m: (-scores[m], m))


def fixed_selections(train: Sequence[Edge], registry: list[str], models: dict[str, Model]) -> dict:
    enforce_partition(train, "train")
    slates = complete_slates(train, registry)
    if not slates:
        raise ValueError("no complete training slates")
    # All slate utilities are integer half-credits divided by the opponent count.
    # Accumulate the numerator exactly so a tied training total stays tied.
    scale = 2 * (len(registry) - 1)
    means = {
        m: sum(round(scale * u[m]) for u in slates.values()) / (scale * len(slates))
        for m in registry
    }
    selection = {"training_utility": choose(means)}
    rankings = {}
    for name in ("global", "head_to_head", "bradley_terry", THREE):
        scores = dict.fromkeys(registry, 0.0)
        for a, b in combinations(registry, 2):
            p, _ = models[name].predict(a, b)
            tie = p[2] / 2 if len(p) == 3 else 0.0
            scores[a] += (p[0] + tie) / (len(registry) - 1)
            scores[b] += (p[1] + tie) / (len(registry) - 1)
        selection[name] = choose(scores)
        rankings[name] = scores
    owners = {r.prompt: r.group for r in train}
    return {
        "selections": selection,
        "mean_training_utility": means,
        "ranking_scores": rankings,
        "training_prompts": len(slates),
        "training_groups": len({owners[p] for p in slates}),
    }
