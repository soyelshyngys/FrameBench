"""Synthetic local fixtures for the shared CLI/HTTP decision and reveal lifecycle."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock, patch

import numpy as np
import pytest

from framebench.development import Edge, complete_slates
from framebench.lexical import Router, Vocabulary
from framebench.workbench.http import Handler, dispatch
from framebench.workbench.service import Archives, MissingArtifact, Workbench

P = "prompt_" + "a" * 24
CLIP = "clip_" + "d" * 24


def toy(tmp_path: Path) -> Workbench:
    # Construct only the dependencies used by the service. Archived fixture utilities
    # come from the same tie-aware complete-slate scorer used in the research pipeline.
    a = object.__new__(Archives)
    a.root = tmp_path
    a.fixed = "a"
    a.provenance = {
        "policies": {"training_selected_fixed": "test", "experimental_lexical": "test"}
    }
    a.manifest = {"files_sha256": {"reports/evidence/phase3a/results.json": "synthetic"}}
    a.router = Router(
        ["a", "b", "c"],
        np.array([[0.1, 0], [0, 1], [-0.1, 0]]),
        Vocabulary(r"(?u)\b\w\w+\b", ["motion"], [1.0]),
    )
    a.catalog = {
        "validation": {
            P: {
                "prompt": "motion",
                "group": "g",
                "clips": {"a": CLIP, "b": "clip_b", "c": "clip_c"},
                "complete": True,
            },
            "partial": {
                "prompt": "scene",
                "group": "g",
                "clips": {"b": "clip_b", "c": "clip_c"},
                "complete": False,
            },
        }
    }
    a.clip_ids = {CLIP, "clip_b", "clip_c"}
    edges = [
        Edge("validation", P, "g", str(i), left, right, label, ())
        for i, (left, right, label) in enumerate(
            [("a", "b", "same"), ("a", "c", "A"), ("b", "c", "A")]
        )
    ]
    a.credits = {
        p: {"group": "g", "utility": u} for p, u in complete_slates(edges, ["a", "b", "c"]).items()
    }
    return Workbench(a, tmp_path / "runs.sqlite3")


def test_decision_before_reveal_and_restart(tmp_path: Path) -> None:
    app = toy(tmp_path)
    with patch.object(
        Archives,
        "credits",
        new_callable=PropertyMock,
        side_effect=AssertionError("early outcome lookup"),
    ):
        _, cases = dispatch(app, "GET", "/api/cases", {}, {})
        assert len(cases) == 1 and set(cases[0]) == {"case_id", "prompt", "generators", "complete"}
        status, r = dispatch(app, "POST", "/api/runs", {}, {"case_id": P})
        assert status == 201 and r["reveal_status"] == "sealed" and "outcome" not in r
        assert app.get(r["run_id"]) == r
        assert not {"label", "utility", "retrospective_max"} & r["decision"].keys()
        assert r["decision"]["lexical"] == "b" and r["decision"]["fixed"] == "a"
        with pytest.raises(KeyError):
            app.reveal("missing")
    restarted = Workbench(app.archives, app.db)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(restarted.reveal, [r["run_id"]] * 3))
    assert rows[0] == rows[1] == rows[2] == app.get(r["run_id"])
    assert rows[0]["decision"] == r["decision"]
    assert rows[0]["outcome"]["fixed_credit"] == rows[0]["outcome"]["lexical_credit"] == 0.75
    assert rows[0]["outcome"]["difference"] == 0
    assert app.history()[0]["revealed"]
    with pytest.raises(ValueError):
        dispatch(app, "POST", f"/api/runs/{r['run_id']}/reveal", {}, {"prompt": "change"})


def test_new_prompt_empty_and_distinct_decisions(tmp_path: Path) -> None:
    app = toy(tmp_path)
    with patch.object(
        Archives,
        "credits",
        new_callable=PropertyMock,
        side_effect=AssertionError("invented outcome"),
    ):
        for prompt in ("", "  ", "outofvocabulary"):
            run = app.decide(prompt=prompt)
            d = run["decision"]
            assert d["retained_features"] == 0 and d["lexical"] == d["fixed"] == "a"
            assert (
                run["reveal_status"] == "no_recorded_outcome" and app.reveal(run["run_id"]) == run
            )
            assert "clips" not in d and "outcome" not in run
        assert len(app.history()) == 3
        assert app.decide(prompt="motion")["decision"]["lexical"] == "b"
        with pytest.raises(ValueError):
            dispatch(app, "POST", "/api/runs", {}, {"case_id": P, "prompt": "foreign"})


def test_create_commits_before_return_without_reading_run_or_reveal(tmp_path: Path) -> None:
    app = toy(tmp_path)
    with patch.object(app, "get", side_effect=AssertionError("premature outcome read")):
        first, second = (app.decide(case_id=P) for _ in range(2))
    assert first["run_id"] != second["run_id"]
    assert app.get(first["run_id"]) == first
    assert first["reveal_status"] == "sealed" and "outcome" not in first


def test_unavailable_arm_incomplete_graph_and_clips(tmp_path: Path) -> None:
    app = toy(tmp_path)
    r = app.decide(case_id="partial")
    assert r["decision"]["fixed"] is None
    o = app.reveal(r["run_id"])["outcome"]
    assert o["state"] == "incomplete_slate" and "lexical_credit" not in o
    assert app.archives.clip(CLIP) is None
    target = tmp_path / "data/cache/clips" / (CLIP + ".mp4")
    target.parent.mkdir(parents=True)
    target.write_bytes(b"synthetic playback fixture")
    assert app.archives.clip(CLIP) == target
    target.unlink()
    target.symlink_to(app.db)
    assert app.archives.clip(CLIP) is None
    with pytest.raises(KeyError):
        app.archives.clip("../../runs.sqlite3")
    app.archives.catalog["validation"][P]["clips"]["unknown"] = "clip_x"
    with pytest.raises(ValueError, match="unsupported"):
        app.recommend(case_id=P)
    with pytest.raises(MissingArtifact, match="catalog"):
        Archives(tmp_path)


def test_cached_clip_transport(tmp_path: Path) -> None:
    app = toy(tmp_path)
    path = tmp_path / "data/cache/clips" / (CLIP + ".mp4")
    path.parent.mkdir(parents=True)
    # Synthetic bytes exercise the transport only.
    path.write_bytes(b"0123456789")
    for header, code, expected in [
        ({}, 200, b"0123456789"),
        ({"Range": "bytes=3-6"}, 206, b"3456"),
        ({"Range": "bytes=-2"}, 206, b"89"),
        ({"Range": "bytes=20-"}, 416, b""),
    ]:
        adapter = Mock(server=SimpleNamespace(app=app), headers=header, wfile=BytesIO())
        Handler.media(adapter, CLIP)
        adapter.send_response.assert_called_once_with(code)
        assert adapter.wfile.getvalue() == expected


def test_selected_media_uses_only_saved_decisions(tmp_path: Path) -> None:
    app = toy(tmp_path)
    with patch.object(
        Archives, "credits", new_callable=PropertyMock, side_effect=AssertionError("early reveal")
    ):
        with pytest.raises(KeyError):
            app.media("missing")
        r = app.decide(case_id=P)
        media = app.media(r["run_id"])
        assert {a["generator"] for a in media} == {"a", "b"}
        assert all(a["case_id"] == P and not a["cached"] for a in media)
        assert all("category" not in a and "utility" not in a for a in media)
        assert app.get(r["run_id"]) == r
        assert app.media(app.decide(prompt="motion")["run_id"]) == []
        assert app.available_cases() == []
        file = tmp_path / "data/cache/clips" / (CLIP + ".mp4")
        file.parent.mkdir(parents=True)
        file.write_bytes(b"bad")
        app.archives.video_receipt = {"clips": {CLIP: {"size": 3, "sha256": "0" * 64}}}
        media = app.media(r["run_id"])
        failed = next(record for record in media if record["clip_id"] == CLIP)
        assert not failed["cached"] and failed["url"] is None and "integrity" in failed["issue"]
        assert app.available_cases() == []
