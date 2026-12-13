"""Pooled structural and consistency checks for the consolidated Rapidata snapshot."""

from collections import Counter, defaultdict
from itertools import combinations
from statistics import median

from framebench.dataset import normalize
from framebench.modern.design import Match, unordered

QUESTIONS = {
    "alignment": "Which video fits the description better?",
    "coherence": "Which video is logically more coherent? (prompt not shown)",
    "preference": "Which video do you prefer aesthetically? (prompt not shown)",
}
SIDES = ("chosen", "rejected")
FIELDS = {
    "prompt",
    "criterion",
    "question",
    "source_datasets",
    "total_votes",
    "chosen_weighted_share",
    "raw_vote_tie",
    *(
        f"{side}_{suffix}"
        for side in SIDES
        for suffix in ("file", "video", "model", "model_id", "votes")
    ),
}
SUMMARY = {
    "model",
    "criterion",
    "votes_for",
    "votes_against",
    "matchups",
    "wins",
    "vote_share",
    "win_rate",
}


def issues(r: dict) -> list[str]:
    if set(r) != FIELDS:
        raise ValueError("Unexpected pairs schema")
    missing = [k for k, v in r.items() if v is None or isinstance(v, str) and not v.strip()]
    if missing:
        return ["missing_" + k for k in missing]
    problems = []
    if QUESTIONS.get(r["criterion"]) != r["question"]:
        problems.append("criterion_question")
    sources = r["source_datasets"]
    if not sources or len(sources) != len(set(sources)) or not all(sources):
        problems.append("source_datasets")
    if any(
        not r[s + "_file"].endswith(".mp4") or not r[s + "_video"].startswith("https://")
        for s in SIDES
    ):
        problems.append("media_reference")
    if r["chosen_file"] == r["rejected_file"] or r["chosen_model_id"] == r["rejected_model_id"]:
        problems.append("self_comparison")
    a, b, n = r["chosen_votes"], r["rejected_votes"], r["total_votes"]
    if any(type(x) is not int or x < 0 for x in (a, b, n)) or a + b != n or n == 0 or a < b:
        problems.append("counts_or_orientation")
    if r["raw_vote_tie"] is not (a == b):
        problems.append("tie_flag")
    if not 0 <= r["chosen_weighted_share"] <= 1:
        problems.append("weighted_share")
    return problems


def check_models(rows: list[dict], totals: dict) -> dict:
    seen = set()
    mismatches = Counter()
    for r in rows:
        if set(r) != SUMMARY:
            raise ValueError("Unexpected models schema")
        key = r["model"], r["criterion"]
        if key in seen or key not in totals or any(v is None for v in r.values()):
            mismatches["duplicate_unknown_or_missing"] += 1
            continue
        seen.add(key)
        expected = totals[key]
        for k in ("votes_for", "votes_against", "matchups", "wins"):
            if r[k] != expected[k]:
                mismatches[k] += 1
        for k, value in {
            "vote_share": expected["votes_for"]
            / (expected["votes_for"] + expected["votes_against"]),
            "win_rate": expected["wins"] / expected["matchups"],
        }.items():
            if not abs(r[k] - value) <= 0.000050001:
                mismatches[k] += 1
    return {
        "rows": len(rows),
        "missing_keys": len(totals.keys() - seen),
        "disagreements": dict(mismatches),
    }


def coverage(matches: list[Match], cohort: list[str]) -> dict:
    files = defaultdict(set)
    previews = defaultdict(set)
    cells = defaultdict(set)
    registry = set()
    prompts = set()
    edges = defaultdict(Counter)
    for m in matches:
        prompts.add(m.prompt)
        for c in (m.left, m.right):
            files[c.file].add((m.prompt, c.model, c.preview))
            previews[c.preview].add(c.file)
            cells[m.prompt, c.model].add(c.file)
            registry.add(c.model)
        edges[m.criterion, m.prompt][m.left.model, m.right.model] += 1
    by_model = {}
    for model in sorted(registry):
        counts = [len(cells[p, model]) for p in prompts]
        by_model[model] = dict(
            prompts=sum(c > 0 for c in counts),
            clips=sum(counts),
            clips_per_prompt=dict(Counter(counts)),
        )
    by_task = {}
    for task in sorted(QUESTIONS):
        graphs = [edges[task, p] for p in prompts]
        support = {
            "|".join(pair): sum(pair in g for g in graphs)
            for pair in combinations(sorted(registry), 2)
        }
        selected = [g[pair] for g in graphs for pair in combinations(sorted(cohort), 2)]
        by_task[task] = dict(
            matchup_prompt_counts=support,
            observed_matchups=sum(n > 0 for n in support.values()),
            universal_matchups=sum(n == len(prompts) for n in support.values()),
            edges_per_prompt=dict(Counter(map(len, graphs))),
            complete_full_slates=sum(len(g) == len(support) for g in graphs),
            cohort_complete=sum(
                all(pair in g for pair in combinations(sorted(cohort), 2)) for g in graphs
            )
            if cohort
            else 0,
            cohort_clip_pairs_per_edge=dict(Counter(selected)),
        )
    return dict(
        prompts=len(prompts),
        normalized_prompts=len({normalize(p) for p in prompts}),
        filenames=len(files),
        ambiguous_filenames=sum(len(x) > 1 for x in files.values()),
        preview_urls=len(previews),
        shared_preview_urls=sum(len(x) > 1 for x in previews.values()),
        models=by_model,
        observed_cells=sum(bool(c) for c in cells.values()),
        clip_multiplicity=dict(Counter(map(len, cells.values()))),
        full_candidate_prompts=sum(all(cells[p, m] for m in registry) for p in prompts),
        tasks=by_task,
    )


def audit(rows: list[dict], models: list[dict], cohort: list[str]) -> dict:
    errors = Counter()
    matches = []
    seen = {}
    names = defaultdict(set)
    pooled = defaultdict(list)
    criteria = defaultdict(set)
    totals = defaultdict(Counter)
    sources = set()
    ties = Counter()
    multiset = Counter()
    multi_pairs = set()
    quality = Counter()
    by_pair = Counter()
    for r in rows:
        problems = issues(r)
        if problems:
            errors.update(problems)
            continue
        m = unordered(r)
        matches.append(m)
        task = m.criterion
        key = m.comparison, task
        # Preserve vote orientation under a side swap, including 50/50 rows.
        counts = {r[s + "_file"]: r[s + "_votes"] for s in SIDES}
        record = m.prompt, counts
        if key in seen:
            errors["repeated_agreeing" if seen[key] == record else "conflicting"] += 1
        seen[key] = record
        n = r["total_votes"]
        by_pair[m.comparison] += n
        criteria[m.comparison].add(task)
        pooled[task].append(n)
        ties[task] += r["raw_vote_tie"]
        quality["weighted_share_below_half"] += r["chosen_weighted_share"] < 0.5
        quality["raw_tie_weighted_below_half"] += (
            r["raw_vote_tie"] and r["chosen_weighted_share"] < 0.5
        )
        sources.update(r["source_datasets"])
        multiset[len(r["source_datasets"])] += 1
        if len(r["source_datasets"]) > 1:
            multi_pairs.add(m.comparison)
        for side in SIDES:
            model = r[side + "_model"]
            names[r[side + "_model_id"]].add(model)
            votes = r[side + "_votes"]
            totals[model, task].update(
                votes_for=votes, votes_against=n - votes, matchups=1, wins=int(side == "chosen")
            )
    if not matches:
        raise ValueError("No valid metadata rows")
    tasks = {
        k: dict(
            rows=len(v),
            votes=sum(v),
            raw_ties=ties[k],
            min=min(v),
            median=median(v),
            max=max(v),
            votes_per_row=dict(Counter(v)),
        )
        for k, v in pooled.items()
    }
    return dict(
        rows=len(rows),
        valid_rows=len(matches),
        votes=sum(by_pair.values()),
        distinct_pairs=len(criteria),
        criteria_per_pair=dict(Counter(map(len, criteria.values()))),
        votes_per_pair_across_questions=dict(Counter(by_pair.values())),
        criteria=tasks,
        errors=dict(errors),
        quality=dict(quality),
        sources=len(sources),
        rows_by_source_count=dict(multiset),
        multi_source_pairs=len(multi_pairs),
        model_table=check_models(models, totals),
        model_names={k: sorted(v) for k, v in names.items()},
        coverage=coverage(matches, cohort),
    )
