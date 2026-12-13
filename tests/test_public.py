"""Exercise the publication guard without real secrets or data."""

import gzip
import hashlib
import json
from pathlib import Path

import pytest


def test_sensitive_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from check_public import scan

    for fake in (b"ghp_" + b"x" * 35, b'"annotator' + b'_id": "example"', b"hf_" + b"y" * 30):
        with pytest.raises(ValueError, match="example.json"):
            scan("example.json", fake)
        with pytest.raises(ValueError, match="example.json.gz"):
            scan("example.json.gz", gzip.compress(fake))


def test_unlisted_and_rehashed_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import check_public as guard

    base = {"files": {}, "pre_publication": dict.fromkeys(guard.EDITED)}
    index = tmp_path / guard.INDEX
    index.write_text(json.dumps(base))
    (tmp_path / "extra.db").write_bytes(b"")
    with pytest.raises(ValueError, match="Unexpected or missing"):
        guard.verify(tmp_path)
    for name in guard.ADDED:
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"")
    base["files"] = dict.fromkeys(
        guard.ADDED | {"extra.db"}, {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
    )
    index.write_text(json.dumps(base))
    with pytest.raises(ValueError, match="Reviewed inventory"):
        guard.verify(tmp_path)
