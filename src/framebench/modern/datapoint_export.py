"""The only modeling inputs come from approved publisher-train rows."""

import json
from dataclasses import asdict
from pathlib import Path

from framebench.dataset import checksum, json_bytes, save
from framebench.development import PARTITIONS
from framebench.modern.acquire import datapoint_tables, verify
from framebench.modern.datapoint import query
from framebench.modern.preferences import Vote, canonical, edges

SPLIT_SHA256 = "117e367b39da972f1b8adafd216c8ef8ab40cbe414e284dee1cb5443038aeb17"


def allowed(split: dict, part: str) -> dict[str, str]:
    if part not in PARTITIONS:
        raise ValueError("Development partitions only")
    blocked = set(split["expanded"])
    reserved = {
        a["group"]
        for p, a in split["assignments"].items()
        if a["publisher"] == "test" or a["partition"] == "test" or p in blocked
    }
    members = {
        p: a["group"]
        for p, a in split["assignments"].items()
        if a["partition"] == part and a["eligible"]
    }
    if not members or reserved & set(members.values()):
        raise ValueError("Reserved or empty development membership")
    return members


def adapt(rows: list[dict], split: dict, part: str) -> list[Vote]:
    members = allowed(split, part)
    result = []
    for r in rows:
        p = r["prompt_id"]
        if p not in members:
            raise ValueError("Out-of-partition prompt")
        row = canonical(
            part,
            members[p],
            p,
            (r["model_a"], r["video_a_key"], r["votes_a"]),
            (r["model_b"], r["video_b_key"], r["votes_b"]),
        )
        if row.total != 10:
            raise ValueError("Invalid judgment count")
        result.append(row)
    if set(edges(result, split["primary"])) != members.keys():
        raise ValueError("Incomplete projection")
    return sorted(result)


def prepare(base: Path, source: dict, archive: Path, dest: Path) -> dict:
    path = archive / "split.json"
    if checksum(path) != SPLIT_SHA256:
        raise ValueError("Unverified split")
    split = json.loads(path.read_bytes())
    tables = datapoint_tables(source)
    for name in ("data/prompts/train.parquet", "data/pairs/train.parquet"):
        verify((base / name).read_bytes(), tables[name])
    results = {}
    cohort = tuple(split["primary"])
    for part in PARTITIONS:
        # Values come from the byte-pinned manifest, never user text.
        ids = tuple(sorted(allowed(split, part)))
        texts = query(
            base,
            f"""select prompt_id,prompt,category from 'data/prompts/train.parquet'
                    where prompt_id in {ids} order by prompt_id""",
        )
        if [r["prompt_id"] for r in texts] != list(ids):
            raise ValueError("Unexpected prompt membership")
        rows = query(
            base,
            f"""select prompt_id,model_a,model_b,video_a_key,video_b_key,votes_a,votes_b
                    from 'data/pairs/train.parquet' where prompt_id in {ids}
                    and model_a in {cohort} and model_b in {cohort}""",
        )
        votes = adapt(rows, split, part)
        payloads = {
            part + ".jsonl": b"".join(json_bytes(asdict(v)) for v in votes),
            part + "_inputs.json": json_bytes(texts),
        }
        for name, payload in payloads.items():
            save(dest / name, payload)
            results[name] = checksum(dest / name)
    expected = json.loads((archive / "development.json").read_bytes())
    for part in PARTITIONS:
        checks = expected["exports"][part]
        if (
            results[part + ".jsonl"] != checks["votes_sha256"]
            or results[part + "_inputs.json"] != checks["texts_sha256"]
        ):
            raise ValueError("Unexpected development export digest")
    return results
