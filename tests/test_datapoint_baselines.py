"""Offline synthetic complete slates. No benchmark inputs required."""

import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from framebench.baselines import Model
from framebench.dataset import checksum
from framebench.modern.datapoint import query
from framebench.modern.datapoint_baselines import cross_validate, load_votes, panel
from framebench.modern.datapoint_export import adapt
from framebench.modern.datapoint_metrics import evaluate, judge_weights
from framebench.modern.preferences import Vote, edges, utility

CFG = dict(
    folds=2,
    seed=62026,
    calibration_bins=10,
    bootstrap_replicates=100,
    bt_l2=1,
    penalties=[1, 100],
    bt_gradient_tolerance=1e-8,
    bt_max_iterations=100,
    gradient_tolerance=1e-7,
    max_iterations=100,
    probability_tolerance=1e-8,
)
REG = ["a", "b"]


def synthetic(part: str = "train") -> list[Vote]:
    return [
        Vote(part, g, str(i), "a", "b", f"a{i}", f"b{i}", k, 10 - k)
        for i, (g, k) in enumerate([("x", 10), ("x", 10), ("y", 1), ("z", 2), ("w", 4)])
    ]


def test_orientation_and_observed_credit() -> None:
    split = dict(
        expanded=[],
        primary=REG,
        assignments={"p": dict(partition="train", publisher="train", eligible=True, group="x")},
    )
    raw = dict(
        prompt_id="p",
        model_a="b",
        video_a_key="b0",
        votes_a=7,
        model_b="a",
        video_b_key="a0",
        votes_b=3,
    )
    (row,) = adapt([raw], split, "train")
    assert (row.a, row.clip_a, row.wins, row.losses) == ("a", "a0", 3, 7)
    assert float(utility(edges([row], REG)["p"], REG)["b"]) == 0.7
    with pytest.raises(ValueError, match="judgment count"):
        adapt([raw | {"votes_b": 2}], split, "train")
    with pytest.raises(ValueError, match="Missing"):
        edges([row], [*REG, "c"])


def test_group_fit_and_ablation() -> None:
    result = panel(synthetic(), REG, CFG, sensitivity=True)
    pred = result["predictions"]
    assert result["fixed_scores"]["a"] == pytest.approx(0.425)
    assert pred["fixed"]["selected"] == "b"
    assert pred["head_to_head"]["selected"] == "a"
    assert pred["head_to_head"]["q"] == pytest.approx([28 / 52])
    assert pred["h2h_group"]["q"] == pytest.approx([(50 * 0.425 + 1) / 52])
    assert pred["bt_group"]["selected"] == "b"
    assert pred["bradley_terry"]["q"][0] > 0.5
    assert result["max_probability_difference"] < 1e-8
    for name, params in result["parameters"].items():
        assert Model(**params).predict("b", "a")[0][0] == pytest.approx(1 - pred[name]["q"][0])


def test_group_cv_is_reproducible_and_refits() -> None:
    rows = synthetic()
    cv = cross_validate(rows, REG, CFG)
    assert cv == cross_validate(rows, REG, CFG)
    assert cv["selected"] == 100
    fold = cv["group_to_fold"]["x"]
    held = cv["trials"][1]["folds"][fold]
    assert held["held"]["groups"] == 2
    altered = [replace(r, wins=0, losses=10) if r.group == "x" else r for r in rows]
    assert (
        held["predictions"]
        == cross_validate(altered, REG, CFG)["trials"][1]["folds"][fold]["predictions"]
    )


def test_reserved_blocked_before_io(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Development partitions"):
        load_votes(tmp_path, {}, {}, "test")
    assignments = {
        p: dict(group="g", publisher="train", partition=part, eligible=True)
        for p, part in [("x", "validation"), ("y", "test")]
    }
    with pytest.raises(ValueError, match="Reserved"):
        load_votes(tmp_path, dict(expanded=["y"], assignments=assignments), {}, "validation")
    with pytest.raises(ValueError, match="train"):
        panel(synthetic("validation"), REG, CFG)


def design(rows: list[Vote]) -> dict:
    return dict(
        primary=REG,
        expanded=[],
        assignments={
            r.prompt: dict(
                group=r.group,
                partition=r.partition,
                publisher="train",
                eligible=True,
                category="demo",
            )
            for r in rows
        },
    )


def test_pairwise_and_maximum() -> None:
    val = synthetic("validation")
    policies = panel(synthetic(), REG, CFG)["predictions"]
    weights = np.array([[r.wins / 10, 10.0] for r in val])
    result = evaluate(val, design(val), CFG, policies, weights)
    assert result["selection"]["fixed"]["utility"]["mean"] == pytest.approx(0.575)
    assert result["selection"]["fixed"]["prompt_macro"] == pytest.approx(0.46)
    assert result["hindsight"]["utility"]["mean"] == pytest.approx(0.825)
    assert result["contrasts"]["head_to_head"]["gains"] == 3
    assert result["probability"]["head_to_head"]["choice_accuracy"]["mean"] == pytest.approx(0.425)
    assert result["balanced_judges"]["selection"]["fixed"]["mean"] == pytest.approx(0.575)


@pytest.mark.skipif(not shutil.which("duckdb"), reason="Optional DuckDB CLI")
def test_approved_ballots_only(tmp_path: Path) -> None:
    files = {}
    for kind in ("responses", "pairs"):
        (tmp_path / "data" / kind).mkdir(parents=True)
    # Reversed source orientation. ID 3 is a synthetic expanded reserve record.
    query(
        tmp_path,
        """
        copy (select p::varchar prompt_id,p pair_key,'b' model_a,'a' model_b
              from range(4) t(p)) to 'data/pairs/train.parquet';
        copy (select p::varchar prompt_id,p pair_key,
              if(i<5,i,10*p+i)::varchar annotator, if(i<5,'b','a') chosen
              from range(4) t(p),range(10) u(i)) to 'data/responses/train.parquet';
    """,
    )
    for path in tmp_path.rglob("*.parquet"):
        files[str(path.relative_to(tmp_path))] = dict(sha256=checksum(path))
    train = [replace(synthetic()[0], wins=5, losses=5)]
    val = [replace(r, wins=5, losses=5, group=r.prompt) for r in synthetic("validation")[1:3]]
    split = design(train + val)
    split["expanded"] = ["3"]
    split["assignments"]["3"] = dict(partition="test", publisher="train", group="3", eligible=True)
    summary, w = judge_weights(tmp_path, dict(files=files), split, train, val)
    assert summary == dict(training=10, validation=15, shared=5, shared_validation_votes=10)
    np.testing.assert_allclose(w, [[1 / 3, 7.5]] * 2)
    with pytest.raises(ValueError, match="disagree"):
        judge_weights(tmp_path, dict(files=files), split, synthetic()[:1], val)
