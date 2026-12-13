"""Synthetic package-boundary checks. No publisher exports or model weights."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from framebench.dataset import checksum
from framebench.workbench import contemporary
from framebench.workbench.http import dispatch
from framebench.workbench.service import MissingArtifact, Workbench


def test_source_mode_without_private_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(contemporary, "snapshot", lambda root: {"files": {}})
    app = Workbench(SimpleNamespace(root=tmp_path), tmp_path / "runs.db")
    status, states = dispatch(app, "GET", "/api/datapoint/status", {}, {})
    assert status == 200 and all(not entry["available"] for entry in states.values())
    with pytest.raises(MissingArtifact, match="separately provisioned"):
        app.decide(study="datapoint", policy="lexical", prompt="an original idea")
    assert not app.history()

    path = tmp_path / "experiments/workbench-v2/summaries.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"datapoint": {"partition": "validation"}}))
    monkeypatch.setattr(contemporary, "SUMMARY", checksum(path))
    assert contemporary.results(tmp_path, "datapoint") == {"partition": "validation"}
    path.write_text("{}")
    with pytest.raises(MissingArtifact):
        contemporary.results(tmp_path, "datapoint")


def test_release_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    import release

    for name in [
        "../x",
        "/secret",
        "data/raw/t",
        "experiments/modern-v2/fit.json",
        "experiments/runs/log.json",
        "docs/demo/private.mp4",
        ".env",
        "runs.sqlite3",
    ]:
        with pytest.raises(ValueError):
            release.check_path(name)
    dep = b'name = "third-party"\nversion = "0.1.0"\n'
    package = b'name = "framebench"\nversion = "0.1.0"\n'
    assert release.stamp("uv.lock", dep + package) == dep + package.replace(b"0.1.0", b"0.2.0")
    assert release.stamp("research/semantic/uv.lock", package) == package
    out = tmp_path / "bundle.tar.gz"
    files = {"README.md": b"reviewed"}
    out.write_bytes(release.pack("demo", files))
    assert out.read_bytes() == release.pack("demo", files)
    release.verify(out, "demo", files)
    with pytest.raises(ValueError):
        release.verify(out, "demo", {"README.md": b"tampered"})
    with pytest.raises(ValueError):
        release.verify(out, "demo", {})
