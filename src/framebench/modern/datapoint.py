"""Datapoint metadata verification, pooled integrity audit and sealed split."""

import json
import os
import subprocess
from pathlib import Path

from framebench.dataset import normalize
from framebench.modern.acquire import datapoint_tables, verify
from framebench.modern.datapoint_design import LATE, Edge, Prompt, design
from framebench.splits import PARTS

TABLES = ("models", "prompts", "pairs", "responses")


def views(names: tuple[str, ...]) -> str:
    return "\n".join(
        f"create temp view {name} as "
        + " union all ".join(
            f"select *, '{part}' publisher from read_parquet('data/{name}/{part}.parquet')"
            for part in (("models",) if name == "models" else ("train", "test"))
        )
        + ";"
        for name in names
    )


VIEWS = views(TABLES)


def query(base: Path, sql: str) -> list[dict]:
    raw = subprocess.check_output(
        ["duckdb", "-init", os.devnull, "-json", "-c", "set threads=1; set timezone='UTC';" + sql],
        cwd=base,
    )
    return json.loads(raw) if raw.strip() else []


def numeric(row: dict) -> dict:
    """DuckDB CLI JSON encodes HUGEINT sums and countif as decimal strings."""
    return {k: int(v) if isinstance(v, str) and v.isdecimal() else v for k, v in row.items()}


def verified(base: Path, source: dict) -> dict:
    version = subprocess.check_output(["duckdb", "--version"], text=True).strip()
    if version.split()[0] != "v1.5.5":
        raise ValueError("Use DuckDB v1.5.5")
    tables = datapoint_tables(source)
    files = {}
    for name, entry in tables.items():
        data = (base / name).read_bytes()
        files[name] = dict(bytes=len(data), sha256=verify(data, entry))
    return dict(
        repo=source["repo"],
        revision=source["revision"],
        license=source["license"],
        duckdb=version,
        files=files,
        bytes=sum(f["bytes"] for f in files.values()),
    )


def structure(base: Path, source: dict, families: dict) -> tuple[dict, dict]:
    # This projection excludes even the vote totals. No response rows enter the design.
    inputs = views(TABLES[:-1])
    registry = query(
        base, inputs + "select model_id,display_name,family from models order by model_id"
    )
    prompts = [
        Prompt(**p)
        for p in query(
            base,
            inputs + "select prompt_id,prompt,category,publisher as source from prompts"
            " order by prompt_id",
        )
    ]
    edges = [
        Edge(**r)
        for r in query(
            base,
            inputs + "select pair_key,prompt_id,model_a,model_b,video_a_key,video_b_key from pairs"
            " order by pair_key",
        )
    ]
    split = design(prompts, edges, registry, families, source)
    info = dict(
        registry=registry,
        unique_text=len({p.prompt for p in prompts}),
        normalized_text=len({normalize(p.prompt) for p in prompts}),
    )
    return split, info


def audit_schema(base: Path, files: dict) -> dict:
    schema = {}
    for name in files:
        kind = name.split("/")[1]
        cols = query(base, f"describe select * from read_parquet('{name}')")
        types = {r["column_name"]: r["column_type"] for r in cols}
        if schema.setdefault(kind, types) != types:
            raise ValueError("Inconsistent shard schemas")
    nulls = {}
    for kind, fields in schema.items():
        expressions = [f'countif("{name}" is null) as "{name}"' for name in fields]
        nulls[kind] = numeric(
            query(base, VIEWS + "select " + ",".join(expressions) + " from " + kind)[0]
        )
    return dict(columns=schema, nulls=nulls)


# The engine returns only pooled counts and residual summaries, never persons or choices.
CHECKS = """
create temp view ballots as
select pair_key,annotator,count(*) n,count(distinct chosen) choices
from responses group by pair_key,annotator;
create temp view counts as
select pair_key,count(*) n,countif(chosen='a') a,countif(chosen='b') b,
       countif(trust_score is null) missing,
       sum(if(chosen='a',coalesce(trust_score,0)::double,0)) ta,
       sum(if(chosen='b',coalesce(trust_score,0)::double,0)) tb
from responses group by pair_key;
create temp view reconciled as
select pairs.*,counts.* exclude(pair_key),
       greatest(abs(ta-trust_weighted_votes_a),abs(tb-trust_weighted_votes_b)) err,
       trust_weighted_votes_a+trust_weighted_votes_b mass
from pairs left join counts using(pair_key);
select
 (select count(*) from models) models,
 (select count(distinct model_id) from models) distinct_models,
 (select count(*) from prompts) prompts,
 (select count(distinct prompt_index) from prompts) prompt_indices,
 (select count(distinct rubric) from prompts) distinct_rubrics,
 (select countif(trim(prompt)='' or trim(rubric)='' or trim(category)='' or
            trim(prompt_id)='' or aspect_ratio<>'16:9') from prompts) unexpected_prompts,
 (select count(*) from responses) responses,
 (select count(*) from responses where chosen not in ('a','b') or trim(annotator)='' or
     not regexp_full_match(country,'[A-Z]{2}') or time_taken_ms<=0 or
     trust_score not between 0 and 1) invalid_responses,
 (select count(*) from responses r left join pairs p using(pair_key)
    where p.pair_key is null or r.prompt_id<>p.prompt_id or r.category<>p.category
      or r.publisher<>p.publisher) response_join_errors,
 (select count(*) from pairs p left join prompts t using(prompt_id)
    where t.prompt_id is null or p.category<>t.category or p.publisher<>t.publisher)
    pair_join_errors,
 (select count(distinct annotator) from responses) annotators,
 (select count(distinct country) from responses) countries,
 (select min(trust_score) from responses) min_trust,
 (select max(trust_score) from responses) max_trust,
 (select countif(n>1) from ballots) repeated_annotator_pair,
 (select countif(choices>1) from ballots) conflicting_annotator_pair,
 (select min(n) from (select count(*) n from responses group by annotator)) min_ballots,
 (select median(n) from (select count(*) n from responses group by annotator)) median_ballots,
 (select max(n) from (select count(*) n from responses group by annotator)) max_ballots,
 count(*) comparisons,count(distinct pair_key) pair_keys,
 count(distinct (least(video_a_key,video_b_key),greatest(video_a_key,video_b_key))) clip_pairs,
 countif(video_a_key<>model_a||'/'||prompt_id or video_b_key<>model_b||'/'||prompt_id
         or trim(pair_key)='') invalid_keys,
 countif(votes_a<0 or votes_b<0 or num_votes<>10 or votes_a+votes_b<>num_votes
    or label_a<>votes_a/num_votes or label_b<>votes_b/num_votes
    or winner<>case when votes_a=votes_b then 'tie'
    when votes_a>votes_b then 'a' else 'b' end) invalid_labels,
 min(n) min_votes,max(n) max_votes,
 countif(n is null or n<>num_votes or a<>votes_a or b<>votes_b) vote_mismatch,
 countif(missing>0) incomplete_trust,
 countif(missing=0) complete_trust,
 countif(missing=0 and err>0.000501) trust_mismatch_complete,
 countif(missing=0 and err>0.001) trust_mismatch_complete_loose,
 countif(err>0.000501) trust_mismatch_null_as_zero,
 countif(trust_weighted_votes_a not between 0 and votes_a or
         trust_weighted_votes_b not between 0 and votes_b or mass<=0) invalid_weighted,
 countif(trust_weighted_votes_a<>round(trust_weighted_votes_a,3) or
         trust_weighted_votes_b<>round(trust_weighted_votes_b,3)) more_than_three_decimals,
 countif(sign(votes_a-votes_b)<>sign(trust_weighted_votes_a-trust_weighted_votes_b))
 changed_outcome,
 countif(votes_a=votes_b) raw_even,
 countif(votes_a=votes_b and trust_weighted_votes_a<>trust_weighted_votes_b) even_broken,
 countif(votes_a<>votes_b and sign(votes_a-votes_b)
          =-sign(trust_weighted_votes_a-trust_weighted_votes_b)) reversed_decisive,
 round(avg(abs(label_a-trust_weighted_votes_a/mass)),8) mean_absolute_share_shift
from reconciled
"""


def validate_audit(schema: dict, totals: dict) -> None:
    if any(
        n
        for table, cols in schema["nulls"].items()
        for field, n in cols.items()
        if (table, field) != ("responses", "trust_score")
    ):
        raise ValueError("Unexpected nulls")
    required_zero = (
        "unexpected_prompts",
        "invalid_responses",
        "response_join_errors",
        "pair_join_errors",
        "repeated_annotator_pair",
        "conflicting_annotator_pair",
        "invalid_keys",
        "invalid_labels",
        "vote_mismatch",
        "invalid_weighted",
    )
    if (
        any(totals[k] for k in required_zero)
        or totals["models"] != totals["distinct_models"]
        or totals["prompts"] != totals["prompt_indices"]
        or not (totals["comparisons"] == totals["pair_keys"] == totals["clip_pairs"])
    ):
        raise ValueError("Datapoint integrity violation")


def views_sql_for_dates(late: str) -> str:
    return (
        VIEWS
        + f"""
        select {late} as second_arm,min(completed_at)::date as earliest,
        max(completed_at)::date as latest
        from responses join pairs using(pair_key) group by 1 order by 1"""
    )


def audit(base: Path, manifest: dict, split: dict, info: dict) -> dict:
    schema = audit_schema(base, manifest["files"])
    totals = numeric(query(base, VIEWS + CHECKS)[0])
    validate_audit(schema, totals)
    late = f"(model_a='{LATE}' or model_b='{LATE}')"
    design_info = query(
        base,
        VIEWS
        + f"""
        select {late} as second_arm,count(distinct prompt_id) prompts,count(*) comparisons,
          count(distinct (least(model_a,model_b),greatest(model_a,model_b))) matchups
        from pairs group by 1 order by 1""",
    )
    windows = query(base, views_sql_for_dates(late))
    publisher = query(
        base,
        VIEWS
        + """
        select publisher,count(distinct prompt_id) prompts,count(*) comparisons,
        sum(num_votes) votes
        from pairs group by 1 order by 1""",
    )
    # Bind only verified local assignments and emit counts, never rater IDs by partition.
    mapping = ",".join(
        "('" + p.replace("'", "''") + "','" + a["partition"] + "'," + str(a["eligible"]) + ")"
        for p, a in split["assignments"].items()
    )
    views = (
        VIEWS + f"create temp view membership as select * from (values {mapping})"
        " v(prompt_id,part,eligible);"
    )
    partitions = query(
        base,
        views
        + f"""
        select part,count(*) votes,countif(not {late} and eligible) primary_votes,
               count(distinct annotator) annotators
        from responses join pairs using(pair_key,prompt_id) join membership using(prompt_id)
        group by 1 order by 1""",
    )
    cross = query(
        base,
        views
        + """
        select n,count(*) annotators from (
            select annotator,count(distinct part) n from responses join membership using(prompt_id)
            group by annotator) group by n order by n""",
    )
    partitions = list(map(numeric, partitions))
    publisher = list(map(numeric, publisher))
    for row in partitions:
        stats = split["coverage"][row["part"]]
        if (
            row["votes"] != 10 * stats["comparisons"]
            or row["primary_votes"] != 10 * stats["primary_complete"] * 91
        ):
            raise ValueError("Unexpected partition volume")
    if {r["part"] for r in partitions} != set(PARTS):
        raise ValueError("Incomplete coverage")
    return info | dict(
        schema=schema,
        totals=totals,
        arms=design_info,
        publisher=publisher,
        partitions=partitions,
        annotator_partitions=cross,
        annotation_dates_utc=windows,
        split_sha256=split["split_sha256"],
    )
