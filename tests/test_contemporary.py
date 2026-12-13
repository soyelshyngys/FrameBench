"""Synthetic study and legacy persistence tests without private fits, media or weights."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest

from framebench.workbench.contemporary import Datapoint, probability, prompt_forecast
from framebench.workbench.http import dispatch
from framebench.workbench.service import MissingArtifact, Workbench


def fake(root: Path) -> Datapoint:
    source = object.__new__(Datapoint)
    source.root = root
    source.registry = ["a", "b"]
    source.fixed = "a"
    source.names = {"a": "A", "b": "B"}
    source.provenance = {"revision": "fixture", "models_sha256": "synthetic"}
    source.members = {"v": "allowed"}
    source.texts = {"v": "ocean"}
    source.models = {
        key: dict(
            kind=key,
            models={key: dict(registry=source.registry, coef=[[0.1, 0], [0, 1]])},
            transform=transform,
        )
        for key, transform in [
            ("lexical", dict(names=["ocean"], idf=[1.0], pattern=r"\b\w+\b")),
            ("semantic", dict(mean=[0.0, 0.0], axes=[[1.0, 0.0]])),
        ]
    }
    source.baselines = {}
    return source


def test_prompt_projection_and_reversal(tmp_path: Path) -> None:
    source = fake(tmp_path)
    pred, _ = prompt_forecast(source.models["semantic"], "ocean", [1.0, 0.0])
    assert pred["selected"] == "b" and pred["q"] == pytest.approx([1 / (1 + np.exp(0.9))])
    with patch.object(source, "embed", return_value=dict(vectors=[[1.0, 0.0]], lengths=[12])):
        d = source.recommend("semantic", None, "  ocean  ")
    assert d["prompt"] == "  ocean  " and d["experimental"] and d["ranking"] == ["b", "a"]
    assert probability(d, "semantic", "b", "a") == pytest.approx(
        1 - probability(d, "semantic", "a", "b")
    )
    with pytest.raises(ValueError):
        probability(d, "semantic", "a", "latest")
    assert source.recommend("lexical", None, "unseen")["retained_features"] == 0
    with pytest.raises(ValueError):
        source.recommend("lexical", None, " ")


def test_offline_unavailable_and_reserved(tmp_path: Path) -> None:
    a = fake(tmp_path)
    assert not a.availability()["semantic"]["available"]
    with pytest.raises(MissingArtifact, match="MiniLM unavailable"):
        a.recommend("semantic", None, "text")
    app = Workbench(SimpleNamespace(root=tmp_path), tmp_path / "test.db")
    app.datapoint = a
    for bad in ("reserve", "train", "../test"):
        with pytest.raises(KeyError):
            app.decide(study="datapoint", policy="lexical", case_id=bad)
    for body in (
        dict(study="datapoint", prompt="x"),
        dict(study="rapidata", policy="lexical", prompt="x"),
        dict(study="datapoint", policy="lexical", prompt="x", partition="test"),
    ):
        with pytest.raises(ValueError):
            dispatch(app, "POST", "/api/runs", {}, body)
    assert not app.history()


def test_legacy_and_modern_history(tmp_path: Path) -> None:
    app = Workbench(SimpleNamespace(root=tmp_path), tmp_path / "history.db")
    legacy = dict(mode="new", prompt="old")
    with app.connect() as db:
        db.execute("insert into decisions values (?,?,?)", ("a" * 32, "2020", json.dumps(legacy)))
    db.close()
    app.datapoint = fake(tmp_path)
    status, cases = dispatch(app, "GET", "/api/datapoint/cases", {}, {})
    assert status == 200 and [r["case_id"] for r in cases] == ["v"]
    with patch.object(app.datapoint, "outcome", side_effect=AssertionError("early reveal")):
        _, run = dispatch(
            app, "POST", "/api/runs", {}, dict(study="datapoint", policy="lexical", case_id="v")
        )
    assert "outcome" not in run and run["reveal_status"] == "sealed"
    resumed = Workbench(app.archives, app.db)
    resumed.datapoint = app.datapoint
    assert resumed.get("a" * 32)["decision"] == legacy
    assert [r["study"] for r in resumed.history()] == ["datapoint", "historical"]
    assert resumed.get(run["run_id"]) == run and resumed.media(run["run_id"]) == []
    with patch.object(resumed.datapoint, "outcome", return_value={"difference": 0.1}) as fetch:
        first = resumed.reveal(run["run_id"])
        assert resumed.reveal(run["run_id"]) == first
        assert first["decision"] == run["decision"]
        fetch.assert_called_once()
    entry = resumed.decide(study="datapoint", policy="lexical", prompt="ocean")
    assert (
        resumed.reveal(entry["run_id"]) == entry
        and entry["reveal_status"] == "no_recorded_outcome"
    )


def test_registry_mismatch_rejected(tmp_path: Path) -> None:
    from framebench.dataset import checksum
    from framebench.workbench.contemporary import PRIVATE

    source = fake(tmp_path)
    path = tmp_path / PRIVATE
    path.parent.mkdir(parents=True)
    source.models["semantic"]["models"]["semantic"]["registry"] = ["b", "a"]
    path.write_text(json.dumps(source.models))
    del source.models
    source.provenance["models_sha256"] = checksum(path)
    with pytest.raises(MissingArtifact, match="Inconsistent"):
        source.recommend("lexical", None, "ocean")
