"""Input-only Datapoint graph and family design. No vote or winner fields."""

import hashlib
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations

from framebench.dataset import json_bytes, normalize
from framebench.modern.design import JACCARD, SEED
from framebench.prompts import tokens
from framebench.splits import PARTS, verify_disjoint

LATE = "p-video-2-pro"


@dataclass(frozen=True)
class Prompt:
    prompt_id: str
    prompt: str
    category: str
    source: str


@dataclass(frozen=True)
class Edge:
    pair_key: str
    prompt_id: str
    model_a: str
    model_b: str
    video_a_key: str
    video_b_key: str

    @property
    def pair(self) -> tuple[str, str]:
        return min(self.model_a, self.model_b), max(self.model_a, self.model_b)


def digest(value: object) -> str:
    return hashlib.sha256(json_bytes(value)).hexdigest()


def components(
    prompts: dict[str, Prompt], edges: list[Edge], families: dict[str, list[str]]
) -> tuple[dict, list]:
    parent = {p: p for p in prompts}

    def root(p: str) -> str:
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    links = []

    def link(a: str, b: str, reason: str) -> None:
        left, right = sorted((root(a), root(b)))
        parent[right] = left
        links.append(dict(a=a, b=b, reason=reason))

    buckets = defaultdict(set)
    words = {}
    for p, record in prompts.items():
        text = normalize(record.prompt)
        buckets["normalized", text].add(p)
        masked = re.sub(r"(?<!\w)'[^']+'|“[^”]+”|\b\d+\b", " SLOT ", text)
        buckets["template", " ".join(tokens(masked))].add(p)
        words[p] = set(tokens(text))
    for edge in edges:
        for clip in (edge.video_a_key, edge.video_b_key):
            buckets["clip", clip].add(edge.prompt_id)
    for motif, members in families.items():
        if not set(members) <= prompts.keys() or len(set(members)) < 2:
            raise ValueError("Invalid family")
        buckets["reviewed/" + motif, motif].update(members)
    for (reason, _), ids in sorted(buckets.items()):
        if len(ids) > 1:
            first, *others = sorted(ids)
            for other in others:
                link(first, other, reason)
    for a, b in combinations(sorted(prompts), 2):
        if len(words[a] & words[b]) >= JACCARD * max(1, len(words[a] | words[b])):
            link(a, b, "jaccard")
    return {p: root(p) for p in sorted(parent)}, links


def allocate(prompts: dict[str, Prompt], groups: dict[str, str]) -> dict[str, str]:
    """Minimize incremental normalized squared loads, with category targets."""
    reserved = {groups[p] for p, r in prompts.items() if r.source == "test"}
    counts = defaultdict(Counter)
    for p, g in groups.items():
        if g not in reserved:
            counts[g].update([prompts[p].category, "_prompts"])
    if not reserved or len(counts) < 2:
        raise ValueError("Too few independent groups")
    order = sorted(counts)
    random.Random(SEED).shuffle(order)
    order.sort(key=lambda g: -counts[g]["_prompts"])
    for c in counts.values():
        c["_groups"] = 1
    totals = sum(counts.values(), Counter())
    loads = [Counter(), Counter()]
    parts = dict.fromkeys(reserved, "test")
    for j, g in enumerate(order):

        def cost(i: int, g: str = g) -> float:
            return (
                sum(
                    (2 * loads[i][k] * v + v * v) / totals[k] for k, v in sorted(counts[g].items())
                )
                / (5, 1)[i]
            )

        empty = [i for i in range(2) if not loads[i]]
        target = min(empty if len(order) - j == len(empty) else range(2), key=cost)
        loads[target].update(counts[g])
        parts[g] = PARTS[target]
    return {p: parts[g] for p, g in groups.items()}


def leakage(prompts: dict[str, Prompt], edges: list[Edge], groups: dict, parts: dict) -> dict:
    if set(parts) != set(prompts) or set(parts.values()) != set(PARTS):
        raise ValueError("Incomplete partition")
    if any(r.source == "test" and parts[p] != "test" for p, r in prompts.items()):
        raise ValueError("Publisher test prompt escaped")
    records = []
    for e in edges:
        p = e.prompt_id
        clips = sorted((e.video_a_key, e.video_b_key))
        for clip, comparison in zip(
            clips, ["key:" + e.pair_key, "clips:" + digest(clips)], strict=True
        ):
            records.append(
                dict(
                    partition=parts[p],
                    prompt=prompts[p].prompt,
                    normalized_prompt=normalize(prompts[p].prompt),
                    group=groups[p],
                    clip=clip,
                    comparison=comparison,
                )
            )
    return verify_disjoint(records)


def coverage(
    prompts: dict[str, Prompt], edges: list[Edge], models: list[str], original: list[str]
) -> dict:
    participants = defaultdict(set)
    graphs = defaultdict(set)
    counts = Counter()
    clips = set()
    for e in edges:
        graphs[e.prompt_id].add(e.pair)
        participants[e.model_a].add(e.prompt_id)
        participants[e.model_b].add(e.prompt_id)
        counts[e.pair] += 1
        clips.update((e.video_a_key, e.video_b_key))
    if set(graphs) != set(prompts):
        raise ValueError("Unmatched prompt")
    required = set(combinations(sorted(original), 2))
    full = set(combinations(sorted(models), 2))
    missing = {
        p: sorted(set(models) - {m for pair in graph for m in pair})
        for p, graph in graphs.items()
        if len({m for pair in graph for m in pair}) < len(models)
    }

    def complete(expected: set) -> int:
        return sum(expected <= g for g in graphs.values())

    return dict(
        prompts=len(prompts),
        categories=dict(Counter(p.category for p in prompts.values())),
        comparisons=len(edges),
        videos=len(clips),
        unique_matchups=len(counts),
        primary_edges=sum(v for pair, v in counts.items() if pair in required),
        primary_complete=complete(required),
        all_complete=complete(full),
        primary_incomplete_ids=sorted(p for p, g in graphs.items() if not required <= g),
        missing_models=missing,
        edge_histogram=dict(Counter(map(len, graphs.values()))),
        prompt_coverage={m: len(participants[m]) for m in models},
        category_coverage={
            m: dict(Counter(prompts[p].category for p in participants[m])) for m in models
        },
        matchup_counts={
            a: {b: counts[min(a, b), max(a, b)] if a != b else None for b in models}
            for a in models
        },
    )


def design(
    inputs: list[Prompt], edges: list[Edge], registry: list[dict], families: dict, source: dict
) -> dict:
    prompts = {p.prompt_id: p for p in inputs}
    models = sorted(r["model_id"] for r in registry)
    original = [m for m in models if m != LATE]
    if len(set(models)) != len(models) or LATE not in models or len(original) < 2:
        raise ValueError("Invalid model cohort")
    if len(prompts) != len(inputs) or any(
        p.source not in ("train", "test") or not normalize(p.prompt) for p in inputs
    ):
        raise ValueError("Invalid or repeated prompt")
    if len({e.pair_key for e in edges}) != len(edges) or len(
        {(e.prompt_id, e.pair) for e in edges}
    ) != len(edges):
        raise ValueError("Duplicate comparison")
    for e in edges:
        if e.prompt_id not in prompts or e.model_a == e.model_b or not set(e.pair) <= set(models):
            raise ValueError("Invalid comparison")
    groups, links = components(prompts, edges, families)
    parts = allocate(prompts, groups)
    stats = {}
    for part in (*PARTS, "all"):
        subset = {p: r for p, r in prompts.items() if part == "all" or parts[p] == part}
        info = coverage(subset, [e for e in edges if e.prompt_id in subset], models, original)
        info["groups"] = len({groups[p] for p in subset})
        info["eligible_groups"] = len(
            {groups[p] for p in subset if p not in info["primary_incomplete_ids"]}
        )
        info["eligible_categories"] = dict(
            Counter(
                r.category for p, r in subset.items() if p not in info["primary_incomplete_ids"]
            )
        )
        if not info["primary_complete"]:
            raise ValueError("No complete primary slates")
        stats[part] = info
    assignments = {
        p: dict(
            partition=parts[p],
            group=g,
            category=prompts[p].category,
            publisher=prompts[p].source,
            eligible=p not in stats["all"]["primary_incomplete_ids"],
        )
        for p, g in groups.items()
    }
    result = dict(
        revision=source["revision"],
        repo=source["repo"],
        seed=SEED,
        jaccard=JACCARD,
        families_sha256=digest(families),
        rule="datapoint-category-load-v1",
        primary=original,
        assignments=assignments,
        links=links,
        group_sizes=dict(Counter(Counter(groups.values()).values())),
        expanded=sorted(
            p for p, r in prompts.items() if parts[p] == "test" and r.source != "test"
        ),
        overlaps=leakage(prompts, edges, groups, parts),
        coverage=stats,
    )
    return result | dict(split_sha256=digest(result))
