"""Freeze an input-only Rapidata alignment pilot and verify identity separation."""

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations

from framebench.dataset import identifier, json_bytes, normalize
from framebench.prompts import tokens
from framebench.splits import FRACTIONS, PARTS, partition, verify_disjoint

SEED = 62026
JACCARD = 0.38


@dataclass(frozen=True, order=True)
class Clip:
    model: str
    file: str
    preview: str


@dataclass(frozen=True)
class Match:
    prompt: str
    criterion: str
    left: Clip
    right: Clip

    @property
    def comparison(self) -> str:
        return identifier("pair", *sorted((self.left.file, self.right.file)))


def unordered(row: dict) -> Match:
    # The published column order reveals preference. Strip it before design.
    sides = sorted(
        Clip(row[s + "_model_id"], row[s + "_file"], row[s + "_video"])
        for s in ("chosen", "rejected")
    )
    return Match(row["prompt"], row["criterion"], *sides)


def prompt_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def components(matches: list[Match], families: dict[str, list[str]]) -> tuple[dict, list]:
    texts = {prompt_key(m.prompt): m.prompt for m in matches}
    parent = {p: p for p in texts}
    buckets = defaultdict(set)
    for m in matches:
        p = prompt_key(m.prompt)
        buckets["normalized", normalize(m.prompt)].add(p)
        for c in (m.left, m.right):
            buckets["file", c.file].add(p)
            buckets["preview", c.preview].add(p)
    for motif, members in families.items():
        if not set(members) <= texts.keys():
            raise ValueError("Family refers to unknown prompt")
        buckets["reviewed", motif].update(members)
    words = {p: set(tokens(text)) for p, text in texts.items()}
    for a, b in combinations(sorted(texts), 2):
        if len(words[a] & words[b]) >= JACCARD * max(1, len(words[a] | words[b])):
            buckets["jaccard", a + b].update((a, b))

    def root(p: str) -> str:
        while parent[p] != p:
            p = parent[p]
        return p

    links = []
    for (reason, _), members in sorted(buckets.items()):
        first, *rest = sorted(members)
        for p in rest:
            a, b = sorted((root(first), root(p)))
            parent[b] = a
            links.append({"reason": reason, "a": first, "b": p})
    return {p: root(p) for p in sorted(texts)}, links


def common_cohort(edges: dict[str, set[tuple[str, str]]]) -> list[str]:
    """Largest model clique fully observed on every prompt, lexical tie break."""
    common = set.intersection(*edges.values())
    models = sorted({m for pair in common for m in pair})
    for n in range(len(models), 1, -1):
        for subset in combinations(models, n):
            if all(pair in common for pair in combinations(subset, 2)):
                return list(subset)
    return []


def check(matches: list[Match], groups: dict, parts: dict) -> dict:
    if set(parts) != set(groups) or set(parts.values()) != set(PARTS):
        raise ValueError("Incomplete assignment")
    records = []
    for match in matches:
        p = prompt_key(match.prompt)
        for clip in (match.left, match.right):
            for identity in ("file:" + clip.file, "preview:" + clip.preview):
                records.append(
                    dict(
                        partition=parts[p],
                        prompt=p,
                        normalized_prompt=normalize(match.prompt),
                        group=groups[p],
                        clip=identity,
                        comparison=match.comparison,
                    )
                )
    return verify_disjoint(records)


def design(matches: list[Match], families: dict, source: dict) -> dict:
    groups, links = components(matches, families)
    parts = partition(groups, SEED)
    edges = {p: set() for p in groups}
    for m in matches:
        if m.criterion == "alignment" and m.left.model != m.right.model:
            edges[prompt_key(m.prompt)].add(tuple(sorted((m.left.model, m.right.model))))
    cohort = common_cohort(edges)
    counts = {}
    for part in PARTS:
        ids = {p for p in groups if parts[p] == part}
        rows = [m for m in matches if prompt_key(m.prompt) in ids]
        counts[part] = dict(
            prompts=len(ids),
            groups=len({groups[p] for p in ids}),
            rows=len(rows),
            clips=len({c.file for m in rows for c in (m.left, m.right)}),
            comparisons=len({m.comparison for m in rows}),
            alignment_edges=len(set.union(*(edges[p] for p in ids))),
            common_cohort_edges=len(cohort) * (len(cohort) - 1) // 2 * len(ids),
        )
    result = dict(
        source=source["repo"],
        revision=source["revision"],
        pairs_sha256=source["metadata"]["data/pairs/train.parquet"]["sha256"],
        seed=SEED,
        fractions=dict(zip(PARTS, FRACTIONS, strict=True)),
        rule="largest-first-v1",
        families_sha256=hashlib.sha256(json_bytes(families)).hexdigest(),
        jaccard=JACCARD,
        links=links,
        component_sizes=dict(Counter(Counter(groups.values()).values())),
        common_alignment_cohort=cohort,
        counts=counts,
        overlaps=check(matches, groups, parts),
        assignments={p: dict(group=g, partition=parts[p]) for p, g in groups.items()},
    )
    result["split_sha256"] = hashlib.sha256(json_bytes(result)).hexdigest()
    return result
