"""Synthetic development-only prompts with controlled direction changes."""

import json
from dataclasses import replace
from math import log
from pathlib import Path

import numpy as np
import pytest
from scipy.special import logit

from framebench.dataset import json_bytes
from framebench.lexical import Router
from framebench.modern.interactions import fit_interactions, objective, predict_text, prompt_text
from framebench.modern.lexical_eval import assess
from framebench.modern.lexical_study import freeze, tune
from framebench.modern.preferences import Vote

CFG = dict(
    bt_l2=1.0,
    bt_gradient_tolerance=1e-8,
    bt_max_iterations=100,
    folds=2,
    seed=62026,
    bootstrap_replicates=200,
    calibration_bins=10,
    gradient_tolerance=1e-7,
    max_iterations=100,
    probability_tolerance=1e-8,
    interaction_l2=[100, 1000],
    min_df=1,
    token_pattern=r"\b\w\w+\b",
    max_features=48,
)
REG = ["a", "b"]


def sample() -> tuple[list[Vote], dict[str, str]]:
    texts = {str(i): ("slow pan" if i % 2 else "fast zoom") + f" unique{i}" for i in range(8)}
    rows = [
        Vote(
            "train",
            str(i // 2),
            str(i),
            "a",
            "b",
            f"a{i}",
            f"b{i}",
            16 if i % 2 else 1,
            4 if i % 2 else 9,
        )
        for i in range(8)
    ]
    return rows, texts


def test_count_objective() -> None:
    p = np.array([0.34, 0.87])
    result = objective(logit(p), np.array([2, 3]), np.array([4, 1]))
    assert result == pytest.approx(-sum(map(log, [0.34] * 2 + [0.66] * 4 + [0.87] * 3 + [0.13])))
    assert objective(np.array([-1000.0, 1000.0]), np.ones(2), np.ones(2)) == 2000


@pytest.mark.parametrize("equal", [False, True])
def test_learn_interactions_and_independent_ablation(equal: bool) -> None:
    rows, texts = sample()
    fit, diagnostics = fit_interactions(rows, texts, REG, CFG, 1, equal_clips=equal)
    identity, _ = fit_interactions(rows, texts, REG, CFG, None, equal_clips=equal)
    assert diagnostics["gradient_inf"] <= 1e-7
    assert identity.coefficients.shape == (2, 1)
    assert identity.probability("slow pan", "a", "b") == identity.probability(
        "fast zoom", "a", "b"
    )
    assert identity.probability("", "a", "b") != pytest.approx(fit.probability("", "a", "b"))
    assert fit.probability("slow pan", "a", "b") > 0.5 > fit.probability("fast zoom", "a", "b")
    for text in ("slow pan", "fast zoom", "", "unobserved"):
        assert fit.probability(text, "a", "b") + fit.probability(text, "b", "a") == pytest.approx(
            1
        )
    assert fit.probability("unobserved", "a", "b") == fit.probability("", "a", "b")
    assert fit.probability("", "a", "b") == fit.probability("fast zoom", "a", "b", zero=True)
    restored = Router.restore(json.loads(json_bytes(fit.serialize())))
    assert predict_text(restored, texts) == predict_text(fit, texts)
    assert "slow pan" in fit.vocabulary.names


def test_cv_vocabulary_and_replay() -> None:
    rows, texts = sample()
    held = {"new": "validationonly", "another": ""}
    run = freeze(rows, texts, held, REG, CFG)
    assert json_bytes(run) == json_bytes(freeze(rows, texts, held, REG, CFG))
    cv = run["cv"]
    for i, models in enumerate(cv["models"]):
        names = models["100"]["model"]["vocabulary"]["names"]
        for r in rows:
            assert (f"unique{r.prompt}" in names) == (cv["folds"][r.group] != i)
    assert cv["selected_l2"] == 1000
    for fitted in run["fit"]["models"].values():
        coverage = fitted["1000"]["coverage"]
        assert coverage["empty_vectors"] == 2
        assert coverage["oov_fraction"] == 1
    assert set(run["predictions"]["votes"]["new"]["lexical"]) == {"q", "selected"}


def test_isolation_and_stops(tmp_path: Path) -> None:
    rows, texts = sample()
    with pytest.raises(ValueError, match="Development"):
        prompt_text(tmp_path, {}, "test")
    with pytest.raises(ValueError, match="development"):
        replace(rows[0], partition="test")
    with pytest.raises(ValueError, match="only train"):
        fit_interactions([replace(rows[0], partition="validation")], texts, REG, CFG, 100)
    with pytest.raises(ValueError, match="Unexpected"):
        tune(rows, texts | {"other": "unapproved"}, REG, CFG)
    with pytest.raises(ValueError, match="Overlapping"):
        freeze(rows, texts, texts, REG, CFG)
    with pytest.raises(ArithmeticError, match="tolerance"):
        fit_interactions(rows, texts, REG, CFG | dict(max_iterations=0), 100)
    with pytest.raises(ValueError, match="matchups"):
        fit_interactions(rows, texts, [*REG, "c"], CFG, 100)


def test_complete_graph_switch_contrast() -> None:
    rows = [
        Vote("validation", "g", "p", "a", "b", "ca", "cb", 1, 3),
        Vote("validation", "g", "p", "a", "c", "ca", "cc", 2, 2),
        Vote("validation", "g", "p", "b", "c", "cb", "cc", 4, 0),
    ]
    pred = {
        "p": {
            "fixed": {"selected": "a"},
            "lexical": {"selected": "b", "q": [0.2, 0.5, 0.9]},
            "identity": {"selected": "a", "q": [0.7, 0.8, 0.6]},
        }
    }
    result = assess(rows, ["a", "b", "c"], CFG, pred, "validation")
    assert result["selection"]["lexical"]["utility"]["mean"] == 0.875
    assert result["contrasts"]["fixed"]["ci95"] == [0.5, 0.5]
    assert result["contrasts"]["identity"]["gains"] == 1
    with pytest.raises(ValueError, match="matchups"):
        assess(rows[:-1], ["a", "b", "c"], CFG, pred, "validation")
    with pytest.raises(ValueError, match="test"):
        assess(rows, ["a", "b", "c"], CFG, pred, "test")


def test_allowlisted_text_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from hashlib import sha256

    text = "synthetic input"
    prompt = sha256(text.encode()).hexdigest()
    other = sha256(b"sealed").hexdigest()
    split = dict(
        assignments={prompt: {"partition": "train"}, other: {"partition": "test"}},
        revision="local",
        pairs_sha256="verified",
    )

    def query(args: list[str], cwd: Path) -> bytes:
        sql = args[-1]
        assert prompt in sql and other not in sql
        assert "SELECT DISTINCT prompt " in sql and "votes" not in sql
        return json_bytes([dict(prompt=text)])

    monkeypatch.setattr("framebench.modern.interactions.checksum", lambda _: "verified")
    monkeypatch.setattr("framebench.modern.interactions.subprocess.check_output", query)
    assert prompt_text(tmp_path, split, "train") == {prompt: text}
    monkeypatch.setattr(
        "framebench.modern.interactions.subprocess.check_output",
        lambda *args, **kwargs: json_bytes([dict(prompt="sealed")]),
    )
    with pytest.raises(ValueError, match="Unexpected"):
        prompt_text(tmp_path, split, "train")


def test_development_decision_requires_consistent_advantage() -> None:
    from framebench.modern.lexical_eval import recommendation

    change = dict(
        mean=0.01,
        ci95=[0.001, 0.02],
        leave_one_out=[0.01] * 6,
        groups=[0.01] * 6,
        gains=4,
        losses=2,
    )
    view = dict(
        contrasts={
            name: change.copy() for name in ("fixed", "head_to_head", "bradley_terry", "identity")
        },
        probability={"lexical": {"log_loss": {"minus_identity": {"mean": -0.001}}}},
    )
    assert recommendation(view, view, view) == "A"
    view["contrasts"]["fixed"]["ci95"] = [-0.01, 0.02]
    assert recommendation(view, view, view) == "B"
    view["contrasts"]["identity"]["mean"] = -0.01
    assert recommendation(view, view, view) == "C"
