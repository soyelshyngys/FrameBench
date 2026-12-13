"""Synthetic fixtures only. No Hub, DuckDB, clip cache or study inputs required."""

import hashlib
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

from framebench.modern.acquire import LIMIT, acquire, bounded_read, fetch, verify
from framebench.modern.design import check, components, design, prompt_key, unordered
from framebench.modern.rapidata import QUESTIONS, audit, issues


def pair(i: int, a: str = "alpha", b: str = "beta") -> dict:
    r = dict(
        prompt=f"synthetic_{i}",
        criterion="alignment",
        question=QUESTIONS["alignment"],
        total_votes=10,
        raw_vote_tie=True,
        chosen_weighted_share=0.55,
        source_datasets=["fixture"],
    )
    for s, m in (("chosen", a), ("rejected", b)):
        r.update(
            {
                s + "_file": f"{i}_{m}.mp4",
                s + "_video": f"https://example.invalid/{i}/{m}",
                s + "_model": m.upper(),
                s + "_model_id": m,
                s + "_votes": 5,
            }
        )
    return r


def response(headers: dict) -> Mock:
    r = Mock(status=200)
    r.getheader = headers.get
    r.read = Mock(side_effect=BytesIO(b"abc").read)
    return r


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Content-Length": "4"},
        {"Content-Length": "3", "Content-Encoding": "gzip"},
        {"Content-Length": "3", "Transfer-Encoding": "chunked"},
    ],
)
def test_unbounded_rejected_before_read(tmp_path: Path, headers: dict) -> None:
    r = response(headers)
    with pytest.raises(ValueError):
        bounded_read(r, 3, tmp_path / "journal", 1)
    r.read.assert_not_called()


def test_budget_persists_on_short_read(tmp_path: Path) -> None:
    r = response({"Content-Length": "4"})
    journal = tmp_path / "journal"
    with pytest.raises(ValueError, match="size"):
        verify(bounded_read(r, 4, journal, LIMIT - 4), {"bytes": 4})
    assert int(journal.read_text()) == LIMIT
    with pytest.raises(ValueError, match="budget"):
        bounded_read(r, 4, journal, 0)
    assert r.read.call_count == 1


def test_redirect_drops_auth_and_gate_fails_closed(tmp_path: Path) -> None:
    first, other = MagicMock(), MagicMock()
    redirect = first.getresponse.return_value.__enter__.return_value
    redirect.status = 302
    redirect.getheader.return_value = "https://cdn-lfs.hf.co/example"
    denied = other.getresponse.return_value.__enter__.return_value
    denied.status = 403
    with patch("framebench.modern.acquire.HTTPSConnection", side_effect=[first, other]):
        with pytest.raises(ValueError, match="403"):
            fetch("https://huggingface.co/example", 10, "fixture", tmp_path / "journal", 0)
    assert "Authorization" in first.request.call_args.kwargs["headers"]
    assert "Authorization" not in other.request.call_args.kwargs["headers"]
    redirect.read.assert_not_called()
    denied.read.assert_not_called()
    assert not (tmp_path / "journal").exists()


def test_failed_verification_never_installs_a_file(tmp_path: Path) -> None:
    name = "data/pairs/train.parquet"
    src = dict(
        repo="fixture",
        revision="pin",
        inventory_bytes=1,
        gate=False,
        metadata={name: {"bytes": 3, "sha256": "bad"}},
    )
    with patch("framebench.modern.acquire.fetch", return_value=b"abc"):
        with pytest.raises(ValueError, match="SHA-256"):
            acquire(tmp_path, {"fixture": src}, "fixture")
    assert not (tmp_path / "fixture" / "pin" / name).exists()


def test_cache_integrity_and_media_exclusion(tmp_path: Path) -> None:
    name = "data/pairs/train.parquet"
    entry = {"bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
    src = {"revision": "pin", "inventory_bytes": 1, "metadata": {name: entry}}
    p = tmp_path / "fixture" / "pin" / name
    p.parent.mkdir(parents=True)
    p.write_bytes(b"abc")
    assert acquire(tmp_path, {"fixture": src}, "fixture")["files"][name]["cache_hit"]
    p.write_bytes(b"abd")
    with pytest.raises(ValueError, match="SHA-256"):
        acquire(tmp_path, {"fixture": src}, "fixture")
    src["metadata"] = {"data/videos/train.parquet": entry}
    with pytest.raises(ValueError, match="allowlist"):
        acquire(tmp_path, {"fixture": src}, "fixture")


def test_count_orientation_and_duplicate_diagnostics() -> None:
    a = pair(1)
    b = pair(1, "beta", "alpha")
    assert unordered(a) == unordered(b)
    conflict = dict(b, chosen_votes=6, rejected_votes=4, raw_vote_tie=False)
    result = audit([a, b, conflict], [], ["alpha", "beta"])
    assert result["errors"] == {"repeated_agreeing": 1, "conflicting": 1}
    assert result["distinct_pairs"] == 1
    assert "tie_flag" in issues(dict(a, raw_vote_tie=False))
    assert "counts_or_orientation" in issues(dict(a, total_votes=11))
    assert "missing_chosen_votes" in issues(dict(a, chosen_votes=None))
    assert "weighted_share" in issues(dict(a, chosen_weighted_share=float("nan")))


def test_repeated_criteria_are_one_pair_and_two_clips() -> None:
    r = pair(1)
    a = audit(
        [r, dict(r, criterion="preference", question=QUESTIONS["preference"])],
        [],
        ["alpha", "beta"],
    )
    assert (a["votes"], a["distinct_pairs"], a["coverage"]["filenames"]) == (20, 1, 2)
    assert a["coverage"]["tasks"]["coherence"]["cohort_complete"] == 0


def test_input_only_grouping_and_common_clique() -> None:
    rows = [pair(i) for i in range(10)]
    rows[1]["chosen_video"] = rows[0]["chosen_video"]
    rows[3]["prompt"] = " SYNTHETIC_2 "
    rows.append(pair(5, "alpha", "gamma"))
    families = {"motif": [prompt_key(rows[i]["prompt"]) for i in (1, 2)]}
    matches = list(map(unordered, rows))
    groups, _ = components(matches, families)
    assert len({groups[prompt_key(m.prompt)] for m in matches[:4]}) == 1
    source = {
        "repo": "fixture",
        "revision": "pin",
        "metadata": {"data/pairs/train.parquet": {"sha256": "test"}},
    }
    plan = design(matches, families, source)
    assert plan["common_alignment_cohort"] == ["alpha", "beta"]
    assert not any(plan["overlaps"].values())
    assert design(list(reversed(matches)), families, source) == plan
    assignments = {p: v["partition"] for p, v in plan["assignments"].items()}
    p = prompt_key(rows[0]["prompt"])
    assignments[p] = "test" if assignments[p] != "test" else "train"
    with pytest.raises(ValueError, match="leakage"):
        check(matches, groups, assignments)
