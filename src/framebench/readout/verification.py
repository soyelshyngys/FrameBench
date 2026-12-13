"""Second calculation from saved matchup probabilities and canonical Overall observations."""

from collections import defaultdict
from statistics import mean

import numpy as np


def independently_verify(grid: dict, observations: list[dict], results: dict, cfg: dict) -> dict:
    matchups = [tuple(pair) for pair in grid["pairs"]]
    per_prompt = defaultdict(list)
    observed = defaultdict(dict)
    for row in observations:
        pid = row["prompt"]
        group = row["group"]
        record = grid["prompts"][pid]
        pair = row["a"], row["b"]
        if record["group"] != group or row["partition"] != grid["partition"]:
            raise ValueError("independent join mismatch")
        label = row["label"]
        if label in ("A", "B", "same"):
            if pair in observed[pid]:
                raise ValueError("repeated usable pair")
            observed[pid][pair] = label
        if label in ("A", "B"):
            j = matchups.index(pair)
            accuracy = {}
            for n in ("lexical", "head_to_head", "identity"):
                p = record["p_a"][n][j]
                accuracy[n] = 0.5 if p == 0.5 else int((p > 0.5) == (label == "A"))
            per_prompt[group, pid].append(accuracy)
    by_group = defaultdict(list)
    for (g, _pid), rows in per_prompt.items():
        by_group[g].append(
            [mean(r[n] for r in rows) for n in ("lexical", "head_to_head", "identity")]
        )
    gs = sorted(by_group)
    group_means = np.array([np.mean(by_group[g], axis=0) for g in gs])
    main = group_means.mean(axis=0)
    r = cfg["bootstrap_replicates"]
    seed = cfg["bootstrap_seed"]
    # Index into group means directly, independently of the production multiplicity matrix.
    sampled = np.random.default_rng(seed).integers(len(gs), size=(r, len(gs)))
    draws = group_means[sampled].mean(axis=1)
    for i, n in enumerate(("lexical", "head_to_head", "identity")):
        target = results["pairs"]["views"]["group"][n]["accuracy"]
        np.testing.assert_allclose(
            [main[i], *np.quantile(draws[:, i], [0.025, 0.975])],
            [target["estimate"], *target["ci95"]],
            rtol=0,
            atol=1e-12,
        )
        if i:
            target = results["pairs"]["lexical_minus"]["group"][n]["accuracy"]
            np.testing.assert_allclose(
                [main[0] - main[i], *np.quantile(draws[:, 0] - draws[:, i], [0.025, 0.975])],
                [target["estimate"], *target["ci95"]],
                rtol=0,
                atol=1e-12,
            )
    deltas = defaultdict(list)
    for pid, labels in observed.items():
        if labels.keys() != set(matchups):
            continue
        record = grid["prompts"][pid]

        def credit(arm: str, labels: dict = labels) -> float:
            return mean(
                0.5 if vote == "same" else int((vote == "A") == (arm == a))
                for (a, b), vote in labels.items()
                if arm in (a, b)
            )

        deltas[record["group"]].append(
            credit(record["selected"]["lexical"]) - credit(cfg["fixed"])
        )
    if deltas:
        gs = sorted(deltas)
        sums = np.array([sum(deltas[g]) for g in gs])
        sizes = np.array([len(deltas[g]) for g in gs])
        picks = np.random.default_rng(seed).integers(len(gs), size=(r, len(gs)))
        boot = sums[picks].sum(axis=1) / sizes[picks].sum(axis=1)
        target = results["slates"]["lexical_minus"]["fixed"]
        np.testing.assert_allclose(
            [sums.sum() / sizes.sum(), *np.quantile(boot, [0.025, 0.975])],
            [target["estimate"], *target["ci95"]],
            rtol=0,
            atol=1e-12,
        )
        for g in gs:
            remaining = [v for h, vals in deltas.items() if h != g for v in vals]
            if remaining:
                np.testing.assert_allclose(
                    mean(remaining),
                    results["slates"]["influence"]["leave_one_out"][g],
                    atol=1e-12,
                    rtol=0,
                )
    return {
        "independent_atol": 1e-12,
        "checked_primary_accuracy_and_paired_intervals": True,
        "checked_slate_difference_interval_and_leave_one_group_out": bool(deltas),
        "decisive_edges": sum(len(v) for v in per_prompt.values()),
        "complete_slates": sum(len(v) for v in deltas.values()),
    }
