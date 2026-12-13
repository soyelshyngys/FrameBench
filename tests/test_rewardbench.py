import hashlib
from pathlib import Path

import pytest

from framebench.rewardbench import verify_snapshot


def test_counts_distinct_prompts_both_sides_and_preserves_labels(tmp_path: Path) -> None:
    path = tmp_path / "fixture.csv"
    data = b"""prompt,A_model,B_model,Overall
"a, b",m1,m2,A
"a, b",m2,m3,same
other,m1,m2,
"""
    path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    result = verify_snapshot(path, digest)
    assert result.sha256 == digest
    assert result.rows == 3
    assert result.distinct_prompt_strings == 2
    assert result.distinct_models == 3
    assert result.overall_labels == {"A": 1, "same": 1, "": 1}


def test_refuses_changed_bytes_before_decoding(tmp_path: Path) -> None:
    path = tmp_path / "changed.csv"
    path.write_bytes(b"\xff")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_snapshot(path, hashlib.sha256(b"original").hexdigest())
