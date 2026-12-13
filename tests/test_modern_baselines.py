"""Small synthetic panels only. No network, source files or model weights."""

import json
from dataclasses import asdict, replace
from fractions import Fraction
from math import log
from pathlib import Path

import numpy as np
import pytest

from framebench.baselines import Model
from framebench.dataset import checksum, json_bytes, save
from framebench.modern.development import adapt, export_path, load_split, project, read_development
from framebench.modern.pilot import estimate, evaluate, folds, run, train_policies
from framebench.modern.preferences import (
    Vote,
    canonical,
    edges,
    fit,
    fixed_policy,
    forecast,
    losses,
    utility,
)

CFG = dict(
    bt_l2=1.0,
    bt_gradient_tolerance=1e-8,
    bt_max_iterations=100,
    folds=2,
    seed=11,
    bootstrap_replicates=100,
    calibration_bins=10,
)
MODELS = ["a", "b"]
SPLIT = {
    "common_alignment_cohort": MODELS,
    "assignments": {
        "p": {"partition": "train", "group": "g"},
        "sealed": {"partition": "test", "group": "t"},
    },
}


def row(p: str = "p", g: str = "g", w: int = 3, l_count: int = 1, part: str = "train") -> Vote:
    return Vote(part, g, p, "a", "b", p + "-a", p + "-b", w, l_count)


def test_order_and_adapter() -> None:
    raw = dict(pid="p", criterion="alignment", total_votes=5)
    left = dict(model_id="b", file="clip-2", votes=4)
    right = dict(model_id="a", file="clip-1", votes=1)

    def convert(x: dict, y: dict) -> Vote:
        return adapt(
            raw
            | {"chosen_" + k: v for k, v in x.items()}
            | {"rejected_" + k: v for k, v in y.items()},
            SPLIT,
            "train",
        )

    r = convert(left, right)
    assert r == convert(right, left)
    assert (r.a, r.wins, r.losses) == ("a", 1, 4)
    assert canonical("train", "g", "p", ("b", r.clip_b, 4), ("a", r.clip_a, 1)) == r
    with pytest.raises(ValueError, match="cohort"):
        convert(left | dict(model_id="x"), right)
    with pytest.raises(ValueError, match="mismatch"):
        convert(left | dict(votes=7), right)
    raw["criterion"] = "quality"
    with pytest.raises(ValueError, match="alignment"):
        convert(left, right)


@pytest.mark.parametrize("wins,other", [(0, 0), (-1, 2), (True, 0), (1.5, 0)])
def test_invalid_counts(wins: int, other: int) -> None:
    with pytest.raises(ValueError, match="counts"):
        row(w=wins, l_count=other)


def test_likelihood_and_individual_brier() -> None:
    q = 0.6
    ll, brier = losses(row(), q)
    assert ll == pytest.approx(-sum(map(log, [q, q, q, 1 - q])) / 4)
    assert brier == pytest.approx(sum((y - q) ** 2 for y in [1, 1, 1, 0]) / 4)
    assert losses(row(w=1, l_count=1), 0.5) == pytest.approx((log(2), 0.25))
    with pytest.raises(ValueError):
        losses(row(), 1)


def test_beta_bt_orientation_serializable_and_counts() -> None:
    rows = [row(), row("q", "g", 0, 10)]
    models = fit(rows, MODELS, CFG)
    assert models == fit(rows[::-1], MODELS, CFG)
    for model in models.values():
        restored = Model(**json.loads(json_bytes(asdict(model))))
        ab = model.predict("a", "b")[0]
        assert restored.predict("b", "a")[0] == ab[::-1]
        assert sum(ab) == pytest.approx(1)
        assert forecast(model)["selected"] == "b"
        with pytest.raises(ValueError):
            model.predict("a", "x")
    assert models["head_to_head"].predict("a", "b")[0][0] == pytest.approx(4 / 16)
    equal = fit(rows, MODELS, CFG, equal_clips=True)["head_to_head"]
    assert equal.predict("a", "b")[0][0] == pytest.approx((0.75 * 7 + 1) / 16)
    bt = models["bradley_terry"]
    assert sum(bt.scores.values()) == pytest.approx(0)
    assert abs(14 * bt.predict("a", "b")[0][0] - 3 + bt.scores["a"]) < 1e-8
    for m in fit([row(w=2, l_count=2)], MODELS[::-1], CFG).values():
        assert forecast(m)["selected"] == "a"


def test_clip_pair_shares_and_missing_edges() -> None:
    a = row()
    b = replace(a, clip_b="other", wins=0, losses=20)
    graph = edges([a, b], MODELS)["p"]
    assert utility(graph, MODELS) == {"a": Fraction(3, 8), "b": Fraction(5, 8)}
    assert utility(graph, MODELS, True)["a"] == Fraction(1, 8)
    with pytest.raises(ValueError, match="Incomplete"):
        utility(graph, [*MODELS, "c"])
    with pytest.raises(ValueError, match="matchups"):
        fit([a], [*MODELS, "c"], CFG)
    with pytest.raises(ValueError, match="Duplicate"):
        edges([a, a], MODELS)
    with pytest.raises(ValueError, match="Ambiguous"):
        edges([a, replace(b, prompt="q")], MODELS)


def test_fixed_and_group_weighting() -> None:
    rows = [row(str(i), "many") for i in range(4)] + [row("last", "single", 0, 4)]
    assert fixed_policy(rows, MODELS) == ("b", {"a": 0.375, "b": 0.625})
    assert fixed_policy([row(w=1)], MODELS)[0] == "a"
    fit_on_other = train_policies([row("other", "different")], MODELS, CFG)
    results = evaluate(rows, MODELS, CFG, dict.fromkeys(["many", "single"], fit_on_other), "train")
    s = results["selection"]
    assert s["fixed"]["utility"]["mean"] == 0.375
    assert s["fixed"]["prompt_macro"] == 0.6
    assert s["uniform"]["utility"]["mean"] == 0.5
    assert s["head_to_head"]["minus_fixed"]["ci95"] == [0, 0]
    h = results["probability"]["head_to_head"]
    assert h["log_loss"]["mean"] == pytest.approx(
        (losses(rows[0], 2 / 3)[0] + losses(rows[-1], 2 / 3)[0]) / 2
    )
    assert h["calibration"]["ece"] == pytest.approx(2 / 3 - 0.375)
    draws = np.array([[0, 2], [1, 1], [2, 0]])
    assert estimate(np.array([0.2, 0.8]), draws)["ci95"] == pytest.approx([0.215, 0.785])


def test_reserved_rejected_before_read_or_adaptation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="development"):
        row(part="test")
    with pytest.raises(ValueError, match="only"):
        read_development(tmp_path, {}, SPLIT, "test")
    with pytest.raises(ValueError, match="only"):
        project(tmp_path, SPLIT, "test")
    for part in ("test", "train", "validation"):
        with pytest.raises(ValueError, match="misassigned"):
            adapt({"pid": "sealed"}, SPLIT, part)
    with pytest.raises(ValueError, match="only train"):
        fit([row(part="validation")], MODELS, CFG)
    with pytest.raises(ValueError, match="only train"):
        fixed_policy([row(part="validation")], MODELS)
    with pytest.raises(ValueError, match="only test"):
        evaluate([row()], MODELS, CFG, {}, "test")


def test_development_only_and_forged_membership(tmp_path: Path) -> None:
    path = export_path(tmp_path, "train")
    save(path, json_bytes(asdict(row())))
    cfg = {"exports": {"train": checksum(path)}}
    assert read_development(tmp_path, cfg, SPLIT, "train") == [row()]
    save(path, json_bytes(asdict(row("sealed", "t"))))
    with pytest.raises(ValueError, match="checksum"):
        read_development(tmp_path, cfg, SPLIT, "train")
    cfg["exports"]["train"] = checksum(path)
    with pytest.raises(ValueError, match="Wrong prompt"):
        read_development(tmp_path, cfg, SPLIT, "train")
    save(tmp_path / "experiments/modern-v2/rapidata/split.json", b"invalid")
    with pytest.raises(ValueError, match="manifest changed"):
        load_split(tmp_path, {"split_file_sha256": "unmatched"})


def test_fold_isolation_and_reproduction() -> None:
    train = [row(str(i), str(i // 2), i, 9 - i) for i in range(8)]
    val = [row("v", "v", 1, 2, "validation")]
    assert folds(train, CFG) == folds(train[::-1], CFG)
    first = run(train, val, MODELS, CFG)
    assert json_bytes(first) == json_bytes(run(train, val, MODELS, CFG))
    changed = run(train, [replace(val[0], wins=100)], MODELS, CFG)
    assert first["final_fit"] == changed["final_fit"]
    assert first["cv"] == changed["cv"]
    assert first["validation"] != changed["validation"]
    for i, fold in enumerate(first["cv_fits"]):
        other = [r for r in train if first["folds"][r.group] != i]
        assert len(other) == 4
        assert train_policies(other, MODELS, CFG) == fold["fit"]
    for bad in [
        replace(val[0], group="1"),
        replace(val[0], prompt="1"),
        replace(val[0], clip_b="1-b"),
    ]:
        with pytest.raises(ValueError, match="overlap"):
            run(train, [bad], MODELS, CFG)


def test_projection_allowlist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(args: list[str], cwd: Path) -> bytes:
        query = args[-1]
        assert cwd == tmp_path
        assert "sha256(prompt) IN ('p'," in query and "sealed" not in query
        assert "criterion='alignment'" in query and "chosen_model_id IN ('a', 'b')" in query
        assert "rejected_model_id IN ('a', 'b')" in query
        return json_bytes(
            [
                dict(
                    pid="p",
                    criterion="alignment",
                    chosen_model_id="a",
                    rejected_model_id="b",
                    chosen_file="1",
                    rejected_file="2",
                    chosen_votes=2,
                    rejected_votes=1,
                    total_votes=3,
                )
            ]
        )

    monkeypatch.setattr("framebench.modern.development.subprocess.check_output", fake)
    assert project(tmp_path / "train.parquet", SPLIT, "train")[0].wins == 2
