"""Descriptive statistics with explicit units, cohorts and denominators."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import combinations
from math import comb
from statistics import mean, median

from framebench.dataset import DIMS, FIELDS, Dataset, annotations
from framebench.prompts import Grouping


def distribution(values: Iterable[float]) -> dict:
    v = sorted(values)
    if not v:
        return {"n": 0}
    return {"n": len(v), "min": v[0], "median": median(v), "mean": mean(v), "max": v[-1]}


def connected(vertices: set[str], edges: set[tuple[str, str]]) -> bool:
    if not vertices:
        return False
    reached = {min(vertices)}
    while True:
        new = (
            reached | {b for a, b in edges if a in reached} | {a for a, b in edges if b in reached}
        )
        if new == reached:
            return reached == vertices
        reached = new


def audit(ds: Dataset, grouping: Grouping) -> tuple[dict, dict]:
    """Return cohort-level audit and prompt-level counts. No fitting or split selection."""
    model_names = sorted({c.model for c in ds.clips.values()})
    clip_counts: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    pair_counts: dict[str, Counter] = defaultdict(Counter)
    pair_prompts: dict[tuple[str, str], set[str]] = defaultdict(set)
    label_counts = {d: Counter() for d in DIMS}
    missing = Counter(dict.fromkeys(FIELDS, 0))
    positions: dict[tuple[str, str], dict[str, Counter]] = defaultdict(
        lambda: defaultdict(Counter)
    )
    repetitions = []
    votes: dict[str, dict[tuple[str, str], Counter]] = {d: defaultdict(Counter) for d in DIMS}
    agreement = {f"{a}|{b}": Counter() for a, b in combinations(DIMS, 2)}
    eligible = {d: Counter() for d in DIMS}
    overall_edges: dict[str, set] = defaultdict(set)
    row_counts = Counter()
    same_model_rows = 0
    for r in ds.rows:
        row_counts[r.prompt_id] += 1
        same_model_rows += r.left.model == r.right.model
        for clip in (r.left, r.right):
            clip_counts[r.prompt_id][clip.model].add(clip.id)
        for d, x in zip(DIMS, r.raw_labels(), strict=True):
            label_counts[d][x] += 1
            missing[d] += x == ""
            pair = (r.left.model, r.right.model)
            if pair[0] != pair[1] and x in ("A", "B"):
                positions[pair][d]["right_first" if r.swapped else "left_first"] += 1
                if x == "A":
                    positions[pair][d]["right_first_wins" if r.swapped else "left_first_wins"] += 1
    for records, labels in annotations(ds.rows):
        r = records[0]
        pair = (r.left.model, r.right.model)
        if len(records) > 1:
            repetitions.append(
                {
                    "prompt_id": r.prompt_id,
                    "comparison": r.comparison,
                    "records": [
                        {"row": x.id, "record": x.record, "labels": x.labels} for x in records
                    ],
                    "consensus": labels,
                }
            )
        if pair[0] != pair[1]:
            pair_counts[r.prompt_id][pair] += 1
            pair_prompts[pair].add(r.prompt_id)
        for d, x in zip(DIMS, labels, strict=True):
            if pair[0] == pair[1]:
                eligible[d]["same_model"] += 1
            elif x is None:
                eligible[d]["conflict"] += 1
            elif x == "":
                eligible[d]["missing"] += 1
            else:
                eligible[d][x] += 1
                votes[d][pair][x] += 1
                if d == "Overall":
                    overall_edges[r.prompt_id].add(pair)
        for (i, a), (j, b) in combinations(enumerate(DIMS), 2):
            x, y = labels[i], labels[j]
            counts = agreement[f"{a}|{b}"]
            if x and y and pair[0] != pair[1]:
                counts["n"] += 1
                counts["equal"] += x == y
                if x != "same" and y != "same":
                    counts["both_decisive"] += 1
                    counts["equal_decisive"] += x == y
    prompts = {}
    rank = Counter()
    for pid in sorted(ds.prompts):
        models = set(clip_counts[pid])
        edges = set(pair_counts[pid])
        possible = comb(len(models), 2)
        complete = len(edges) == possible
        measurable = overall_edges[pid]
        rank["three_or_more_connected"] += len(models) >= 3 and connected(models, edges)
        rank["three_or_more_complete"] += len(models) >= 3 and complete
        rank["three_or_more_complete_overall"] += len(models) >= 3 and len(measurable) == possible
        rank["full_registry_complete"] += len(models) == len(model_names) and complete
        rank["full_registry_complete_overall"] += (
            len(models) == len(model_names) and len(measurable) == possible
        )
        prompts[pid] = {
            "rows": row_counts[pid],
            "videos_per_model": {m: len(clip_counts[pid][m]) for m in sorted(models)},
            "observed_model_pairs": len(edges),
            "possible_model_pairs": possible,
            "overall_eligible_model_pairs": len(measurable),
            **grouping.profiles[pid],
        }
    matrices = {}
    rates = {}
    for d in DIMS:
        entries = {}
        totals: dict[str, Counter] = defaultdict(Counter)
        for (a, b), v in sorted(votes[d].items()):
            n = v.total()
            entries[f"{a}|{b}"] = {
                "left_wins": v["A"],
                "right_wins": v["B"],
                "ties": v["same"],
                "n": n,
                "left_credit": (v["A"] + 0.5 * v["same"]) / n,
            }
            for model, side in ((a, "A"), (b, "B")):
                totals[model].update({"wins": v[side], "ties": v["same"], "n": n})
        matrices[d] = entries
        rates[d] = {
            m: {**v, "credit": (v["wins"] + 0.5 * v["ties"]) / v["n"]}
            for m, v in sorted(totals.items())
        }
    model_stats = {}
    for m in model_names:
        clips = [c for c in ds.clips.values() if c.model == m]
        model_stats[m] = {
            "videos": len(clips),
            "prompts": sum(m in p["videos_per_model"] for p in prompts.values()),
            "row_appearances": sum((r.left.model == m) + (r.right.model == m) for r in ds.rows),
            "fps": distribution(c.fps for c in clips),
            "fps_counts": dict(Counter(c.fps for c in clips)),
            "frames": distribution(c.frames for c in clips),
            "seconds": distribution(c.frames / c.fps for c in clips),
        }
    pos = {}
    for d in DIMS:
        standardized = []
        for s in positions.values():
            v = s[d]
            if v["left_first"] and v["right_first"]:
                standardized.append(
                    (
                        v["left_first_wins"] / v["left_first"]
                        + v["right_first_wins"] / v["right_first"]
                    )
                    / 2
                )
        a, b = label_counts[d]["A"], label_counts[d]["B"]
        pos[d] = {
            "raw_A_among_decisive": a / (a + b) if a + b else None,
            "balanced_A_among_decisive": mean(standardized) if standardized else None,
            "pairs_with_both_orders": len(standardized),
        }
    scope_prompts = set(ds.prompts)
    group_sizes = Counter(grouping.group[p] for p in scope_prompts)
    result = {
        "rows": len(ds.rows),
        "raw_prompts": len(ds.prompts),
        "repeated_prompt_occurrences_beyond_first": len(ds.rows) - len(ds.prompts),
        "observed_model_prompt_pairs": sum(len(x) for x in clip_counts.values()),
        "possible_edges_among_observed_models": sum(
            x["possible_model_pairs"] for x in prompts.values()
        ),
        "observed_model_edges": sum(x["observed_model_pairs"] for x in prompts.values()),
        "videos": len(ds.clips),
        "unordered_clip_pairs": len({r.comparison for r in ds.rows}),
        "prompt_clip_pairs": len({(r.prompt_id, r.comparison) for r in ds.rows}),
        "same_model_rows": same_model_rows,
        "different_model_rows": len(ds.rows) - same_model_rows,
        "swapped_rows": sum(r.swapped for r in ds.rows),
        "missing_by_field": dict(missing),
        "raw_labels": label_counts,
        "position": pos,
        "duplicates": repetitions,
        "eligible_consensus": eligible,
        "pairwise_preferences": matrices,
        "global_win_rates": rates,
        "agreement": agreement,
        "models": model_stats,
        "model_pair_prompt_coverage": {
            "|".join(k): len(v) for k, v in sorted(pair_prompts.items())
        },
        "ranking_support": rank,
        "comparisons_per_prompt": distribution(row_counts.values()),
        "rows_per_prompt_histogram": dict(Counter(row_counts.values())),
        "models_per_prompt_histogram": dict(
            Counter(len(v["videos_per_model"]) for v in prompts.values())
        ),
        "videos_per_observed_model_prompt": distribution(
            n for p in prompts.values() for n in p["videos_per_model"].values()
        ),
        "prompt_lengths_tokens": distribution(p["tokens"] for p in prompts.values()),
        "prompt_lengths_characters": distribution(p["characters"] for p in prompts.values()),
        "group_size_histogram": dict(Counter(group_sizes.values())),
        "tie_rates": {
            d: v["same"] / (v.total() - v[""]) if v.total() > v[""] else None
            for d, v in label_counts.items()
        },
        "clip_characteristics": {
            "fps": distribution(c.fps for c in ds.clips.values()),
            "frames": distribution(c.frames for c in ds.clips.values()),
            "seconds": distribution(c.frames / c.fps for c in ds.clips.values()),
        },
    }
    return result, prompts
