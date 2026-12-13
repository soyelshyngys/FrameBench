"""Offline synthetic gated-source checks. No credentials or real records."""

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from framebench.modern.acquire import datapoint_tables, datapoint_token, token
from framebench.modern.datapoint import CHECKS, numeric, query, validate_audit
from framebench.modern.datapoint_design import (
    LATE,
    Edge,
    Prompt,
    components,
    coverage,
    design,
    leakage,
)
from framebench.modern.datapoint_export import adapt, allowed, prepare

SOURCE = dict(revision="fixture", repo="local")
REG = [dict(model_id=m) for m in ("a", "b", LATE)]


def test_dataset_login_is_scoped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("HF_TOKEN_PATH", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    (tmp_path / "token").write_text("default-fixture")
    (tmp_path / "stored_tokens").write_text("[chosen]\nhf_token = read-fixture\n")
    assert datapoint_token(tmp_path) == token() == "default-fixture"
    selector = tmp_path / "datapoint-login"
    selector.write_text("chosen")
    assert datapoint_token(tmp_path) == "read-fixture"
    assert token() == "default-fixture"
    selector.write_text("unknown")
    with pytest.raises(ValueError, match="unavailable"):
        datapoint_token(tmp_path)
    monkeypatch.setenv("HF_TOKEN", "override-fixture")
    assert datapoint_token(tmp_path) == "override-fixture"


def test_seven_tables_only() -> None:
    source = json.loads(
        (Path(__file__).parents[1] / "configs/modern-v2/sources.json").read_bytes()
    )["datapoint"]
    tables = datapoint_tables(source)
    assert len(tables) == 7 and all(t.endswith(".parquet") for t in tables)
    assert sum(v["bytes"] for v in tables.values()) == 5232497
    for modified in (
        {"revision": "main"},
        {"metadata": tables | {"data/videos/train.parquet": {}}},
    ):
        with pytest.raises(ValueError):
            datapoint_tables(source | modified)


def graph() -> tuple[list[Prompt], list[Edge]]:
    prompts = [
        Prompt(str(i), t, "scene", "train" if i else "test")
        for i, t in enumerate(("rain", "sun", "moon", "wind", "fog", "snow", "light", "night"))
    ]
    edges = [
        Edge(p.prompt_id, p.prompt_id, "a", "b", "a/" + p.prompt_id, "b/" + p.prompt_id)
        for p in prompts
    ]
    return prompts, edges


def test_component_transitivity_and_publisher_holdout() -> None:
    prompts, edges = graph()
    prompts[1] = replace(prompts[1], prompt="  RAIN ")
    edges[2] = replace(edges[2], video_a_key=edges[1].video_a_key)
    groups, _ = components({p.prompt_id: p for p in prompts}, edges, {"motif": ["2", "3"]})
    assert groups["0"] == groups["1"] == groups["2"] == groups["3"]
    study = design(prompts, edges, REG, {"motif": ["2", "3"]}, SOURCE)
    assert study["expanded"] == ["1", "2", "3"]
    assert study == design(prompts[::-1], edges[::-1], REG, {"motif": ["2", "3"]}, SOURCE)
    assert not any(study["overlaps"].values())
    assert study["coverage"]["all"]["primary_complete"] == 8
    assert study["coverage"]["all"]["all_complete"] == 0
    assert study["coverage"]["all"]["matchup_counts"]["a"][LATE] == 0
    with pytest.raises(ValueError, match="Duplicate"):
        design(prompts, edges + [edges[1]], REG, {}, SOURCE)


def test_missing_pair_is_ineligible_and_template_links() -> None:
    prompts, edges = graph()
    records = {p.prompt_id: p for p in prompts}
    records["1"] = replace(records["1"], prompt="Sign 'MONDAY' 41")
    records["2"] = replace(records["2"], prompt="Sign 'FRIDAY' 17")
    groups, links = components(records, edges, {})
    assert groups["1"] == groups["2"] and any(x["reason"] == "template" for x in links)
    edges[3] = replace(edges[3], model_a=LATE, video_a_key="late")
    view = coverage(records, edges, ["a", "b", LATE], ["a", "b"])
    assert view["primary_complete"] == 7 and view["primary_incomplete_ids"] == ["3"]


@pytest.mark.parametrize("field", ["clip", "comparison", "group", "official"])
def test_reject_cross_partition(field: str) -> None:
    prompts, edges = graph()
    records = {p.prompt_id: p for p in prompts}
    groups = {p: p for p in records}
    parts = dict.fromkeys(records, "train") | {"0": "test", "1": "validation"}
    if field == "official":
        parts.update({"0": "train", "2": "test"})
    elif field == "clip":
        edges[2] = replace(edges[2], video_a_key=edges[0].video_a_key)
    elif field == "comparison":
        edges[2] = replace(edges[2], pair_key=edges[0].pair_key)
    else:
        groups["2"] = groups["0"]
    with pytest.raises(ValueError, match="leakage|Publisher"):
        leakage(records, edges, groups, parts)


def test_projection_orientation_and_expanded_reserve(tmp_path: Path) -> None:
    split = design(*graph(), REG, {"family": ["0", "1"]}, SOURCE)
    members = allowed(split, "train")
    assert "0" not in members and "1" not in members
    with pytest.raises(ValueError, match="Development"):
        allowed(split, "test")
    with pytest.raises(ValueError, match="Out-of-partition"):
        adapt([{"prompt_id": "1"}], split, "train")
    rows = [
        dict(
            prompt_id=p,
            model_a="b",
            model_b="a",
            votes_a=3,
            votes_b=7,
            video_a_key="b/" + p,
            video_b_key="a/" + p,
        )
        for p in members
    ]
    assert all(r.wins == 7 and r.a == "a" for r in adapt(rows, split, "train"))
    split["assignments"]["1"]["partition"] = "train"
    with pytest.raises(ValueError, match="Reserved"):
        allowed(split, "train")
    (tmp_path / "split.json").write_text(json.dumps(split))
    with pytest.raises(ValueError, match="Unverified"):
        prepare(tmp_path, SOURCE, tmp_path, tmp_path)


@pytest.mark.skipif(not shutil.which("duckdb"), reason="Optional DuckDB CLI")
def test_pooled_reconciliation(tmp_path: Path) -> None:
    sql = """
    create table models as select 'a' model_id union all select 'b';
    create table prompts as select 'p' prompt_id,'x' category,'train' publisher,1 prompt_index,
        'test' rubric,'text' prompt,'16:9' aspect_ratio;
    create table pairs as select 'k' pair_key,'p' prompt_id,'x' category,'train' publisher,
        'a' model_a,'b' model_b,'a/p' video_a_key,'b/p' video_b_key,5 votes_a,5 votes_b,
        10 num_votes,0.5 label_a,0.5 label_b,'tie' winner,
        2.5 trust_weighted_votes_a,2.5 trust_weighted_votes_b;
    create table responses as select 'k' pair_key,'p' prompt_id,'x' category,'train' publisher,
        i::varchar annotator,'KZ' country,1 time_taken_ms,0.5::float trust_score,
        if(i<5,'a','b') chosen from range(10) t(i);
    """

    def run(extra: str = "") -> dict:
        return numeric(query(tmp_path, sql + extra + CHECKS)[0])

    schema = {"nulls": {"responses": {"trust_score": 0}}}
    validate_audit(schema, run())
    assert run()["trust_mismatch_complete"] == 0
    mismatch = run("update pairs set trust_weighted_votes_a=2.1;")
    assert mismatch["trust_mismatch_complete"] == 1 and mismatch["vote_mismatch"] == 0
    missing = run("update responses set trust_score=null where annotator='0';")
    assert missing["incomplete_trust"] == 1 and missing["complete_trust"] == 0
    repeated = run("update responses set annotator='0' where annotator='9';")
    assert repeated["repeated_annotator_pair"] == repeated["conflicting_annotator_pair"] == 1
    for bad in (
        repeated,
        run("update responses set chosen='a';"),
        run("update pairs set winner='a';"),
    ):
        with pytest.raises(ValueError, match="integrity"):
            validate_audit(schema, bad)
