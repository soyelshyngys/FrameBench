"""Offline fixtures are invented for tests and contain no source observations."""

import csv
import io
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from framebench.audit import audit
from framebench.dataset import DIMS, FIELDS, acquire, annotations, checksum, load_dataset
from framebench.pipeline import freeze, prepare_split, verify_frozen
from framebench.splits import partition, verify_assignments, verify_disjoint


def example(scene: str = "Toy pear tumbles", number: int = 1) -> dict[str, str]:
    return {
        "prompt": scene,
        "path_A": f"videos/zeta/{number}.mp4",
        "path_B": f"videos/alpha/{number}.mp4",
        "A_model": "zeta",
        "B_model": "alpha",
        "fps_A": "24",
        "fps_B": "8",
        "num_frames_A": "48.0",
        "num_frames_B": "16",
        "VQ": "A",
        "MQ": "B",
        "TA": "same",
        "Overall": "",
    }


def csv_file(path: Path, records: list[dict[str, str]], fields: tuple[str, ...] = FIELDS) -> Path:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)
    return path


def synthetic_config(digest: str) -> dict:
    return {
        "seed": 1729,
        "dataset": {"sha256": digest, "filename": "fixture.csv"},
        "grouping": {"jaccard": 0.72, "candidate_floor": 0.25, "sequence": 0.82, "version": 1},
    }


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("VQ", "tie"),
        ("Overall", "C"),
        ("prompt", " "),
        ("A_model", ""),
        ("path_B", "../bad.mp4"),
        ("fps_A", "NaN"),
        ("fps_B", "0"),
        ("num_frames_A", "0.5"),
        ("num_frames_B", "inf"),
    ],
)
def test_bad_record_is_located(tmp_path: Path, field: str, bad: str) -> None:
    path = csv_file(tmp_path / "bad.csv", [example() | {field: bad}])
    with pytest.raises(ValueError, match="record 1"):
        load_dataset(path, checksum(path))


def test_schema_and_digest(tmp_path: Path) -> None:
    path = csv_file(tmp_path / "schema.csv", [example()], FIELDS[:-1])
    with pytest.raises(ValueError, match="schema"):
        load_dataset(path, checksum(path))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_dataset(path, "0" * 64)


def test_rejects_inconsistent_clip(tmp_path: Path) -> None:
    path = csv_file(tmp_path / "clip.csv", [example(), example() | {"fps_A": "12"}])
    with pytest.raises(ValueError, match="inconsistent clip"):
        load_dataset(path, checksum(path))


def test_swap_and_consensus(tmp_path: Path) -> None:
    origin = example()
    reverse = origin.copy()
    for a, b in (
        ("path_A", "path_B"),
        ("A_model", "B_model"),
        ("fps_A", "fps_B"),
        ("num_frames_A", "num_frames_B"),
    ):
        reverse[a], reverse[b] = origin[b], origin[a]
    reverse.update(VQ="B", MQ="B")
    path = csv_file(tmp_path / "swap.csv", [origin, reverse, reverse])
    ds = load_dataset(path, checksum(path))
    left, right, repeat = ds.rows
    assert left.comparison == right.comparison and left.left == right.left
    assert left.swapped and not right.swapped
    assert left.left.frames == 16 and left.right.fps == 24
    assert left.labels == ("B", "A", "same", "")
    assert left.raw_labels() == tuple(origin[d] for d in DIMS)
    assert right.id != repeat.id
    pairs = list(annotations(ds.rows))
    assert len(pairs) == 1 and len(pairs[0][0]) == 3
    assert pairs[0][1] == ("B", None, "same", "")
    path = csv_file(path, [reverse, origin, reverse])
    shuffled = load_dataset(path, checksum(path))
    assert {r.id for r in ds.rows} == {r.id for r in shuffled.rows}


def test_audit_denominators_and_within_model_pair(tmp_path: Path) -> None:
    x = example() | {"Overall": "same"}
    y = example("Second scene", 2) | {"Overall": "A"}
    within = example("Third scene", 3) | {"B_model": "zeta", "path_B": "videos/zeta/variant.mp4"}
    path = csv_file(tmp_path / "audit.csv", [x, x, y, within])
    ds = load_dataset(path, checksum(path))
    groups, _ = prepare_split(ds, synthetic_config(checksum(path)))
    a, _ = audit(ds, groups)
    assert a["same_model_rows"] == 1
    assert a["global_win_rates"]["Overall"]["zeta"] == {
        "wins": 1,
        "ties": 1,
        "n": 2,
        "credit": 0.75,
    }
    assert a["missing_by_field"]["Overall"] == 1
    assert a["model_pair_prompt_coverage"] == {"alpha|zeta": 2}
    assert a["tie_rates"]["Overall"] == pytest.approx(2 / 3)


def test_inputs_only_and_shared_clip_components(tmp_path: Path) -> None:
    records = [
        example("Wooden pear tumbles", 1),
        example("Unrelated sky description", 1),
        example("Lake reeds rustle", 2),
        example("Satin banner flutters", 3),
        example("LAKE  reeds rustle", 4),
        example("a girl is walking forward, /camera up", 5),
        example("a girl is walking forward, /camera orbit", 6),
    ]
    path = csv_file(tmp_path / "group.csv", records)
    ds = load_dataset(path, checksum(path))
    config = synthetic_config(checksum(path))
    g, m = prepare_split(ds, config)
    ids = [r.prompt_id for r in ds.rows]
    assert g.group[ids[0]] == g.group[ids[1]]
    assert g.group[ids[2]] == g.group[ids[4]]
    assert g.group[ids[5]] == g.group[ids[6]]
    changed = replace(ds, rows=[replace(r, labels=("B",) * 4) for r in reversed(ds.rows)])
    assert prepare_split(changed, config)[1] == m
    assignments = {p: v["partition"] for p, v in m["prompts"].items()}
    assignments[ids[1]] = next(x for x in assignments.values() if x != assignments[ids[0]])
    with pytest.raises(ValueError, match="leakage"):
        verify_assignments(ds, g.group, assignments)
    frozen = tmp_path / "split.json"
    freeze(frozen, ds, g, m)
    frozen.write_text(frozen.read_text().replace("largest-first-v1", "corrupted"))
    with pytest.raises(ValueError, match="checksum"):
        verify_frozen(frozen, ds, g, m)
    with pytest.raises(ValueError, match="checksum"):
        freeze(frozen, ds, g, m)


@pytest.mark.parametrize("field", ["prompt", "normalized_prompt", "group", "clip", "comparison"])
def test_independent_leakage_detection(field: str) -> None:
    train = {
        k: f"train-{k}" for k in ("prompt", "normalized_prompt", "group", "clip", "comparison")
    }
    test = {k: f"test-{k}" for k in train}
    test[field] = train[field]
    with pytest.raises(ValueError, match="cross-partition leakage"):
        verify_disjoint([train | {"partition": "train"}, test | {"partition": "test"}])


def test_too_few_groups() -> None:
    with pytest.raises(ValueError, match="three independent"):
        partition({"a": "x", "b": "y"}, 7)


def test_failed_acquisition_preserves_raw_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "fixture.csv"
    source = {
        "sha256": "0" * 64,
        "repository": "fixture/example",
        "revision": "abc",
        "filename": target.name,
    }
    monkeypatch.setattr("framebench.dataset.urlopen", lambda *args, **kwargs: io.BytesIO(b"bad"))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        acquire(target, source)
    assert list(tmp_path.iterdir()) == []
    target.write_bytes(b"existing")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        acquire(target, source)
    assert target.read_bytes() == b"existing"


def test_cli_reproducibility_and_dev_scope(tmp_path: Path) -> None:
    path = csv_file(
        tmp_path / "synthetic.csv",
        [
            example(s, i)
            for i, s in enumerate(
                [
                    "Tiny cactus",
                    "Soft violin",
                    "Purple boat",
                    "Warm bread",
                    "Dim lamp",
                    "Empty box",
                ]
            )
        ],
    )
    config = tmp_path / "config.toml"
    config.write_text(
        f'seed=1729\n[dataset]\nsha256="{checksum(path)}"\nfilename="synthetic.csv"\n'
        "[grouping]\njaccard=0.72\nsequence=0.82\ncandidate_floor=0.25\nversion=1\n"
    )
    script = Path(__file__).resolve().parents[1] / "scripts/dataset.py"
    manifests = []
    for name in ("first", "second"):
        output = tmp_path / name
        flags = [
            "--output",
            str(output),
            "--frozen",
            str(output / "split.json"),
            "--config",
            str(config),
            "--csv",
            str(path),
        ]
        for command in ("run", "verify-split", "eda"):
            subprocess.run(
                [sys.executable, str(script), command, *flags], check=True, capture_output=True
            )
        manifests.append(
            {p.relative_to(output): checksum(p) for p in output.rglob("*") if p.is_file()}
        )
        assert json.loads((output / "development/audit.json").read_text())["rows"] < 6
    assert manifests[0] == manifests[1]
    profiles = json.loads((output / "development/prompt_inventory.json").read_text())
    assert all("nearest_prompt" not in p and "nearest_jaccard" not in p for p in profiles.values())
