"""Preference counts, complete generator slates and identity-only policies."""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import fsum, log, log1p
from statistics import mean

import numpy as np

from framebench.baselines import Model, choose, fit_bt
from framebench.development import PARTITIONS

Pair = tuple[str, str]


@dataclass(frozen=True, order=True)
class Vote:
    partition: str
    group: str
    prompt: str
    a: str
    b: str
    clip_a: str
    clip_b: str
    wins: int
    losses: int

    def __post_init__(self) -> None:
        if self.partition not in PARTITIONS:
            raise ValueError("Only development observations are permitted")
        if not all((self.prompt, self.group, self.a, self.b, self.clip_a, self.clip_b)):
            raise ValueError("Missing identity")
        if self.a >= self.b or self.clip_a == self.clip_b:
            raise ValueError("Expected distinct canonical candidates and clips")
        if any(type(x) is not int or x < 0 for x in (self.wins, self.losses)) or not self.total:
            raise ValueError("Invalid vote counts")

    @property
    def total(self) -> int:
        return self.wins + self.losses

    @property
    def pair(self) -> Pair:
        return self.a, self.b


def canonical(
    partition: str,
    group: str,
    prompt: str,
    left: tuple[str, str, int],
    right: tuple[str, str, int],
) -> Vote:
    (a, ca, k), (b, cb, other) = sorted((left, right))
    return Vote(partition, group, prompt, a, b, ca, cb, k, other)


def losses(row: Vote, q: float) -> tuple[float, float]:
    """Per-choice cross entropy and Brier, without expanding the vote counts."""
    if not 0 < q < 1:
        raise ValueError("Expected interior probability")
    return (
        -(row.wins * log(q) + row.losses * log1p(-q)) / row.total,
        (row.wins * (1 - q) ** 2 + row.losses * q**2) / row.total,
    )


def require(rows: list[Vote], part: str) -> None:
    if part not in PARTITIONS or not rows or any(r.partition != part for r in rows):
        raise ValueError(f"Expected only {part} development rows")


def edges(rows: list[Vote], registry: list[str]) -> dict[str, dict[Pair, list[Vote]]]:
    expected = set(combinations(sorted(registry), 2))
    if not rows or not expected or len(set(registry)) != len(registry):
        raise ValueError("Empty population or invalid registry")
    grouped = defaultdict(lambda: defaultdict(list))
    owners = {}
    clips = {}
    pairs = set()
    for r in rows:
        if owners.setdefault(r.prompt, r.group) != r.group:
            raise ValueError("Prompt spans groups")
        for model, clip in ((r.a, r.clip_a), (r.b, r.clip_b)):
            if clips.setdefault(clip, (r.prompt, model)) != (r.prompt, model):
                raise ValueError("Ambiguous clip")
        if (r.clip_a, r.clip_b) in pairs:
            raise ValueError("Duplicate comparison")
        pairs.add((r.clip_a, r.clip_b))
        grouped[r.prompt][r.pair].append(r)
    if any(set(graph) != expected for graph in grouped.values()):
        raise ValueError("Missing or unsupported generator matchups")
    return grouped


def utility(
    graph: dict[Pair, list[Vote]], registry: list[str], pool_votes: bool = False
) -> dict[str, Fraction]:
    if set(graph) != set(combinations(sorted(registry), 2)) or not graph:
        raise ValueError("Incomplete slate")
    credit = {m: Fraction(0) for m in registry}
    for (a, b), records in graph.items():
        if not records:
            raise ValueError("Missing clip observations")
        if pool_votes:
            share = Fraction(sum(r.wins for r in records), sum(r.total for r in records))
        else:
            share = mean(Fraction(r.wins, r.total) for r in records)
        credit[a] += share
        credit[b] += 1 - share
    return {m: v / (len(registry) - 1) for m, v in credit.items()}


def fixed_policy(train: list[Vote], registry: list[str]) -> tuple[str, dict[str, float]]:
    require(train, "train")
    groups = defaultdict(list)
    for graph in edges(train, registry).values():
        r = next(iter(graph.values()))[0]
        groups[r.group].append(utility(graph, registry))
    scores = {m: mean(mean(s[m] for s in group) for group in groups.values()) for m in registry}
    best = min(registry, key=lambda m: (-scores[m], m))
    return best, {m: float(s) for m, s in scores.items()}


def fit(
    train: list[Vote], registry: list[str], cfg: dict, *, equal_clips: bool = False
) -> dict[str, Model]:
    require(train, "train")
    edges(train, registry)
    mode = "equal_clips" if equal_clips else "votes"
    average = sum(r.total for r in train) / len(train)
    counts = defaultdict(lambda: np.zeros(2))
    for r in sorted(train):
        mass = average / r.total if equal_clips else 1.0
        counts[r.pair] += mass * np.array([r.wins, r.losses])
    pairs = defaultdict(dict)
    for (a, b), v in counts.items():
        pairs[a][b] = ((v + 1) / (v.sum() + 2)).tolist()
    scores, diagnostics = fit_bt(dict(counts), cfg)
    return {
        "head_to_head": Model("head_to_head", mode, registry, {}, dict(pairs), {"beta": [1, 1]}),
        "bradley_terry": Model("bradley_terry", mode, registry, scores, {}, diagnostics),
    }


def forecast(model: Model) -> dict:
    scores = {
        a: fsum(model.predict(a, b)[0][0] for b in model.registry if b != a)
        / (len(model.registry) - 1)
        for a in model.registry
    }
    return {
        "selected": choose(scores),
        "ranking": sorted(scores, key=lambda a: (-scores[a], a)),
        "means": scores,
    }
