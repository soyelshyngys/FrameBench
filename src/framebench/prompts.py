"""Input-only prompt characterization and auditable connected components."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import combinations

from framebench.dataset import Dataset, identifier, normalize

# Explicit reviewed scene or slot structures. A generic camera prefix alone is insufficient.
FAMILIES = {
    "fixed camera, action and background": r"^the camera remains still,.*the background",
    "city-view inscription with varying scripts": r"^generate the text .*in the city view",
    "walking girl with slash camera command": r"^a girl is walking forward, /camera",
    "street pedestrian illumination": r"overlooking the street, pedestrians walking",
    "tabletop rolling ball material": r"ball rolls on a smooth tabletop",
    "supermarket teddy bear camera variation": r"teddy bear at the supermarket",
    "full-body shot of man performing action": r"camera shots at a man's entire body",
    "garment and material demonstration": r"^static camera, a model wearing",
    "animal first-person viewpoint": r"^a first-person pov shot from (a deer|a cat|an eagle)",
    "driver perception and response scenario": r"autonomous (vehicle|car)|^fpv in the car",
    "robotic manipulation demonstration": r"robotic arms?\b",
    "spider-web droplets transforming into galaxies": r"(?=.*spider)(?=.*droplets)(?=.*galaxies)",
    "plain horseback cowboy": r"(?=.*cowboy)(?=.*plain)(?=.*horse)",
    "cheetah sprint on savanna": r"(?=.*cheetah)(?=.*savanna)",
    "runway model shot progression": r"model walking down a runway",
    "bucket-carrying girl": r"asian girl ran off happily",
    "people counted on bed": r"^(three|four) people on the bed",
    "stealing something in a setting": r"is stealing something in",
    "ground-level skyline": r"the camera moves through the city from a ground-level perspective",
}
TAGS = {
    "sports or performance cue": r"\b(athlete|stadium|tennis|soccer|football|ballet|gymnast)\b",
    "landscape cue": r"\b(forest|mountains?|beach|rainforest|desert|lake|canyon)\b",
    "news or documentary cue": r"\b(news|broadcast|documentary|document the)\b",
    "manipulation cue": r"\b(grasp\w*|pick\w* up|pour\w*|fold\w*|assembl\w*|gripper)\b",
    "camera direction": r"\bcamera\b|\b(close.up|wide|tracking|aerial|medium) shot",
    "requested text rendering": r"generate the text|letters?\b|word[s]? [\"“]|spell(?:s|ing)? out",
    "fantasy or science fiction": (
        r"\b(dragon|unicorn|fantasy|futuristic|spaceship|alien|mythical)\b"
    ),
    "human subject cue": (
        r"\b(man|woman|boy|girl|men|women|people|person|"
        r"child|children|athlete|dancer|family)\b"
    ),
    "animal subject cue": (
        r"\b(dog|cat|bird|eagle|horse|lioness|tiger|wolf|wolves|cheetah|fish|"
        r"monkey|butterfly|spider|elephant|fox|panda|deer|dolphin)\b"
    ),
    "machine or vehicle cue": r"\b(robot|robotic|car|vehicle|drone|motorcycle|truck|machine)\b",
    "sequence cue": r"\b(then|before|after|transition[s]?|sequence|while|simultaneously)\b",
    "explicit speed cue": r"\b(rapid\w*|slow\w*|fast|speed|quick\w*)\b",
    "physical action cue": (
        r"\b(walk\w*|run(?:s|ning)?|jump\w*|fly(?:ing)?|swim\w*|roll\w*|"
        r"kick\w*|turn\w*|lift\w*|spin\w*|paddl\w*|danc\w*)\b"
    ),
}


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", normalize(text))


@dataclass
class Grouping:
    group: dict[str, str]
    edges: list[dict[str, object]]
    profiles: dict[str, dict]
    statistics: dict


def group_prompts(
    ds: Dataset, jaccard: float, sequence: float, candidate_floor: float
) -> Grouping:
    ids = sorted(ds.prompts)
    parent = {p: p for p in ids}
    edges: list[dict[str, object]] = []

    def root(p: str) -> str:
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    def link(p: str, q: str, reason: str, score: float | None = None) -> None:
        if p == q:
            return
        a, b = sorted((root(p), root(q)))
        parent[b] = a
        edges.append({"p": p, "q": q, "reason": reason, "score": score})

    texts = {p: normalize(ds.prompts[p]) for p in ids}
    words = {p: tokens(t) for p, t in texts.items()}
    sets = {p: set(ws) for p, ws in words.items()}
    profiles = {}
    buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    for p, t in texts.items():
        families = [k for k, pattern in FAMILIES.items() if re.search(pattern, t)]
        tags = [k for k, pattern in TAGS.items() if re.search(pattern, t)]
        profiles[p] = {
            "tokens": len(words[p]),
            "characters": len(ds.prompts[p]),
            "families": families,
            "cue_tags": tags,
            "motion_cue_types": len(
                set(tags) & {"physical action cue", "sequence cue", "explicit speed cue"}
            ),
        }
        buckets["normalized text", t].append(p)
        for family in families:
            buckets["template or reviewed motif", family].append(p)
    for row in ds.rows:
        for clip in (row.left, row.right):
            buckets["shared clip", clip.id].append(row.prompt_id)
    reasons = Counter()
    for (kind, key), members in sorted(buckets.items()):
        unique = sorted(set(members))
        for q in unique[1:]:
            reason = f"{kind}: {key}" if kind == "template or reviewed motif" else kind
            link(unique[0], q, reason)
            reasons[kind] += 1
    nearest = {p: (0.0, "") for p in ids}
    for p, q in combinations(ids, 2):
        union = sets[p] | sets[q]
        score = len(sets[p] & sets[q]) / max(1, len(union))
        nearest[p] = max(nearest[p], (score, q))
        nearest[q] = max(nearest[q], (score, p))
        if score >= jaccard:
            link(p, q, "token Jaccard", round(score, 6))
            reasons["token Jaccard"] += 1
        elif score >= candidate_floor:
            ratio = SequenceMatcher(None, words[p], words[q], autojunk=False).ratio()
            if ratio >= sequence:
                link(p, q, "ordered token similarity", round(ratio, 6))
                reasons["ordered token similarity"] += 1
    clusters: dict[str, list[str]] = defaultdict(list)
    for p in ids:
        clusters[root(p)].append(p)
        profiles[p]["nearest_jaccard"], profiles[p]["nearest_prompt"] = nearest[p]
    groups = {p: identifier("group", *members) for members in clusters.values() for p in members}
    sizes = Counter(map(len, clusters.values()))
    stats = {
        "components": len(clusters),
        "size_histogram": dict(sorted(sizes.items())),
        "largest": max(sizes),
        "normalized_strings": len(set(texts.values())),
        "edges_by_rule": dict(reasons),
        "tag_counts": dict(Counter(t for v in profiles.values() for t in v["cue_tags"])),
        "family_counts": dict(Counter(f for v in profiles.values() for f in v["families"])),
        "untagged": sum(not x["cue_tags"] for x in profiles.values()),
        "motion_cue_histogram": dict(Counter(v["motion_cue_types"] for v in profiles.values())),
    }
    return Grouping(groups, edges, profiles, stats)
