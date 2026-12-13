"""Offline synthetic controls for the reserved readout boundary."""

from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from framebench.baselines import Model
from framebench.development import Edge, enforce_partition
from framebench.lexical import Router, Vocabulary
from framebench.readout.frozen import Frozen, persist, predict
from framebench.readout.scoring import align, evaluate, influence, project
from framebench.readout.verification import independently_verify


def fixture() -> tuple[Frozen, dict, list[Edge]]:
    gs = {"p1": "g1", "p2": "g1", "p3": "g2", "p4": "g3", "p5": "g3"}
    registry = ["a", "b", "c"]
    vocab = Vocabulary(r"(?u)\b\w\w+\b", ["motion"], [1.0])
    lexical = Router(registry, np.array([[0.1, 0], [0, 1.0], [-0.1, -1.0]]), vocab)
    identity = Router(registry, np.array([[0.1], [0], [-0.1]]), None)
    ref_args = ("prompt", registry, {"a": 0.1, "b": 0.0, "c": -0.1}, {}, {})
    f = Frozen(
        {
            "fixed": "a",
            "primary_target": 0.02,
            "bootstrap_seed": 1729,
            "bootstrap_replicates": 100,
        },
        {"prompts": {p: {"partition": "test", "group": g} for p, g in gs.items()}},
        lexical,
        identity,
        Model("head_to_head", *ref_args),
        Model("bradley_terry", *ref_args),
        {},
    )
    texts = {p: "missing" if p == "p3" else "motion" for p in gs}
    with patch.object(
        Vocabulary, "fit", side_effect=AssertionError("inference attempted fitting")
    ):
        grid = predict(f, texts, "test")
    labels = [
        ("B", "B", "A"),
        ("same", "A", "B"),
        ("A", "B", "same"),
        ("B", "", "A"),
        (None, "A", "B"),
    ]
    edges = [
        Edge("test", p, gs[p], p + a + b, a, b, label, ((p + a + b + "r", label or ""),))
        for p, codes in zip(gs, labels, strict=True)
        for (a, b), label in zip(grid["pairs"], codes, strict=True)
    ]
    return f, grid, edges


def test_label_free_grid_and_orientation() -> None:
    f, grid, _ = fixture()
    assert len(grid["prompts"]) == 5
    for p, r in grid["prompts"].items():
        assert "label" not in r
        assert r["selected"]["lexical"] == ("a" if p == "p3" else "b")
        for i, (a, b) in enumerate(grid["pairs"]):
            assert r["p_a"]["lexical"][i] == pytest.approx(
                1 - f.lexical.probability("missing" if p == "p3" else "motion", b, a)
            )
    assert (
        grid["prompts"]["p3"]["scores"]["lexical"] == grid["prompts"]["p3"]["scores"]["zero_text"]
    )
    with pytest.raises(ValueError, match="foreign input"):
        predict(f, {"foreign": "motion"}, "test")


def test_alignment_complete_slates_and_independent_check() -> None:
    f, grid, edges = fixture()
    r = evaluate(grid, edges, f.owners("test"), "test", f.cfg)
    assert r["pairs"]["coverage"] == {"comparisons": 11, "prompts": 5, "groups": 3}
    assert r["slates"]["coverage"] == {"comparisons": 9, "prompts": 3, "groups": 2}
    assert r["slates"]["observations"]["p2"]["utility"]["a"] == 0.75
    assert r["slates"]["switch_counts"] == {"gains": 1, "losses": 1, "neutral": 0}
    assert independently_verify(grid, [asdict(e) for e in edges], r, f.cfg)["decisive_edges"] == 11
    for bad in [
        replace(edges[0], group="foreign"),
        replace(edges[0], a="b", b="a"),
        replace(edges[0], partition="validation"),
    ]:
        with pytest.raises(ValueError, match="unmatched"):
            align(grid, [bad], f.owners("test"), "test")
    with pytest.raises(ValueError, match="duplicate"):
        align(grid, edges + [edges[0]], f.owners("test"), "test")
    with pytest.raises(ValueError, match="exclusively train"):
        enforce_partition(edges, "train")


def test_prediction_freeze_precedes_outcome_access(tmp_path: Path) -> None:
    f, _, _ = fixture()
    with (
        patch(
            "framebench.readout.scoring.open_frozen_grid",
            side_effect=ValueError("missing committed freeze"),
        ),
        patch(
            "framebench.readout.scoring.scoped_lines", side_effect=AssertionError("label access")
        ),
    ):
        with pytest.raises(ValueError, match="missing committed freeze"):
            project(tmp_path, f, "test")
    persist(tmp_path, Path("grid"), b"original")
    with pytest.raises(ValueError, match="preserving"):
        persist(tmp_path, Path("grid"), b"changed")
    assert (tmp_path / "grid").read_bytes() == b"original"


def test_omission_respects_group_size_and_sign() -> None:
    result = influence(np.array([2, 2, -1, 0]), ["a", "a", "b", "c"])
    assert result["leave_one_out"] == {"a": -0.5, "b": 4 / 3, "c": 1.0}
    assert result["sign_changes"]
    assert result["concentration"]["positive"]["largest_share"] == 1.0
