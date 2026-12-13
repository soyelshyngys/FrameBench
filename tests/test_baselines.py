"""Synthetic generator identities and outcomes for the Phase 3A protocol."""

import json
import tomllib
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pytest

from framebench.baseline_evaluation import (
    evaluate_pairs,
    evaluate_slates,
    group_draws,
    group_totals,
    metrics,
    row_statistics,
)
from framebench.baselines import (
    Model,
    decision,
    fit_bt,
    fit_models,
    fixed_selections,
    sigmoid,
    weights,
)
from framebench.development import Edge, complete_slates, population, read_edges, scoped_lines

CFG = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "configs/baselines.toml").read_text()
) | {"bootstrap_replicates": 80}


def edge(i: int, label: str | None, a: str = "x", b: str = "y", p: str | None = None) -> Edge:
    prompt = p or str(i)
    return Edge("train", prompt, prompt, f"c{i}", a, b, label, ((f"r{i}", label or ""),))


def test_select_before_decoding_label(tmp_path: Path) -> None:
    ledger = tmp_path / "rows.jsonl"
    train = "prompt_" + "1" * 24
    test = "prompt_" + "2" * 24
    # Undecodable excluded payload would fail if its outcomes were parsed.
    ledger.write_bytes(
        (
            '{"prompt_id":"' + test + '","labels":invalid}\n{"prompt_id":"' + train + '","ok":1}\n'
        ).encode()
    )
    assert list(scoped_lines(ledger, {train})) == [{"prompt_id": train, "ok": 1}]


def test_consensus_population_and_incomplete_slate() -> None:
    conflict = replace(edge(1, None), annotations=(("one", "B"), ("two", "same")))
    rows = [conflict, edge(2, ""), edge(3, "same"), edge(4, "A")]
    audit = population(rows)
    assert audit["rows"] == 5 and audit["comparisons"] == 4 and audit["duplicates"] == 1
    assert audit["conflicts"] == audit["missing"] == audit["ties"] == 1
    assert audit["binary"]["comparisons"] == 1 and audit["three_class"]["comparisons"] == 2
    assert not complete_slates(rows, ["x", "y", "z"])


def test_fixed_pseudocounts_swap_and_roundtrip() -> None:
    rows = [edge(i, label) for i, label in enumerate(["A", "A", "A", "B", "same", ""])]
    models = fit_models(rows, CFG, "prompt")
    assert models["head_to_head"].predict("x", "y")[0] == pytest.approx((4 / 6, 2 / 6))
    assert models["three_class"].predict("x", "y")[0] == pytest.approx((4 / 8, 2 / 8, 2 / 8))
    assert models["global"].predict("x", "y")[0][0] == pytest.approx(0.8)
    for model in models.values():
        p, _ = model.predict("x", "y")
        q, _ = model.predict("y", "x")
        assert sum(p) == pytest.approx(1)
        assert q == pytest.approx((p[1], p[0], *p[2:]))
        assert Model(**json.loads(json.dumps(asdict(model)))).predict("x", "y") == model.predict(
            "x", "y"
        )
    assert decision("x", "y", [0.5, 0.5]) == "A" and decision("y", "x", [0.5, 0.5]) == "B"
    assert decision("y", "x", [1 / 3] * 3) == "same"


def test_unsupported_and_separation() -> None:
    rows = [edge(0, "A"), edge(1, "A", "y", "z"), edge(2, "same", "q", "x")]
    models = fit_models(rows, CFG, "prompt")
    assert models["head_to_head"].predict("x", "z")[1] == "global_fallback"
    assert models["bradley_terry"].diagnostics["converged"]
    assert abs(sum(models["bradley_terry"].scores.values())) < 1e-12
    assert models["three_class"].predict("q", "x")[0][2] == 0.5
    for name, candidates in [
        ("three_class", ("x", "z")),
        ("head_to_head", ("x", "q")),
        ("bradley_terry", ("x", "new")),
        ("global", ("x", "x")),
    ]:
        with pytest.raises(ValueError, match="unsupported"):
            models[name].predict(*candidates)
    with pytest.raises(ValueError, match="connected"):
        fit_bt({("a", "b"): np.array([1.0, 0.0]), ("c", "d"): np.array([1.0, 0.0])}, CFG)
    with pytest.raises(ArithmeticError, match="convergence"):
        fit_bt({("a", "b"): np.array([100.0, 0.0])}, CFG | {"bt_max_iterations": 0})
    assert sigmoid(1000.0) == 1 and sigmoid(-1000.0) == 0


def test_fit_population_and_heldout_guard() -> None:
    train = [edge(0, "A"), edge(1, "B")]
    val = [replace(r, partition="validation", label="B") for r in train]
    test = [replace(train[0], partition="test")]
    models = fit_models(train, CFG, "prompt")
    frozen = json.dumps({k: asdict(v) for k, v in models.items()}, sort_keys=True)
    evaluate_pairs(
        val, {"global": models["global"]}, 2, CFG, {r.comparison: {"predictions": {}} for r in val}
    )
    assert json.dumps({k: asdict(v) for k, v in models.items()}, sort_keys=True) == frozen
    for heldout in (val, test):
        with pytest.raises(ValueError):
            fit_models(train + heldout, CFG, "prompt")
        with pytest.raises(ValueError):
            fixed_selections(heldout, ["x", "y"], models)
    with pytest.raises(ValueError):
        evaluate_pairs(test, models, 2, CFG, {})
    with pytest.raises(ValueError):
        evaluate_slates(test, ["x", "y"], {}, CFG)
    with pytest.raises(ValueError):
        read_edges(Path("unused"), CFG, "test")


def test_slate_tie_credit_and_training_selection() -> None:
    rows = [
        edge(0, "A", "a", "b", "p"),
        edge(1, "same", "a", "c", "p"),
        edge(2, "A", "b", "c", "p"),
    ]
    registry = ["a", "b", "c"]
    assert complete_slates(rows, registry) == {"p": {"a": 0.75, "b": 0.5, "c": 0.25}}
    selection = fixed_selections(rows, registry, fit_models(rows, CFG, "prompt"))
    assert selection["selections"]["training_utility"] == "a"
    val = [replace(r, partition="validation", label="B") for r in rows]
    res = evaluate_slates(val, registry, selection, CFG)["views"]["prompt"]
    assert res["training_utility"]["estimate"] == 0
    assert res["uniform"]["estimate"] == 0.5 and res["headroom"]["estimate"] == 1


def test_cluster_resampling_equals_explicit_block_replay() -> None:
    groups = ["G", "G", "G", "H"]
    prompts = ["p", "p", "q", "r"]
    index, draws = group_draws(groups, 7, 25)
    assert np.array_equal(draws, group_draws(groups, 7, 25)[1])
    assert np.all(draws.sum(axis=1) == 2) and np.any(draws[:, 0] == 2)
    loss = np.array([0.1, 0.9, 0.3, 0.8])
    for mode in ("prompt", "group", "row"):
        mass = weights(prompts, groups, mode)
        totals = group_totals(np.column_stack((mass, mass * loss, mass * (loss - 0.2))), index)
        boot = draws @ totals
        assert np.allclose((boot[:, 1] - boot[:, 2]) / boot[:, 0], 0.2)
        for n, rep in enumerate(draws):
            members = []
            for g, count in enumerate(rep):
                for copy in range(count):
                    members.extend(
                        (i, f"{groups[i]}.{copy}", f"{prompts[i]}.{copy}")
                        for i in np.flatnonzero(index == g)
                    )
            ids, gg, pp = zip(*members, strict=True)
            assert np.average(loss[list(ids)], weights=weights(pp, gg, mode)) == pytest.approx(
                boot[n, 1] / boot[n, 0]
            )


def test_expected_null_and_multiclass_metrics() -> None:
    null = row_statistics(np.array([0, 0, 1]), np.full((3, 2), 0.5), np.zeros(3, dtype=int), True)
    score = metrics(null.sum(axis=0), 2)
    assert score["accuracy"][0] == 0.5 and score["brier"][0] == 0.25
    assert score["log_loss"][0] == pytest.approx(np.log(2))
    out = row_statistics(np.array([2]), np.array([[0.2, 0.3, 0.5]]), np.array([2]), False)
    score = metrics(out.sum(axis=0), 3)
    assert score["brier"][0] == pytest.approx(0.38) and score["tie_f1"][0] == 1
