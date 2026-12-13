"""Select historical validation clips and verify bounded, atomic cache installation."""

import hashlib
import json
import os
import re
import stat
import tempfile
import zlib
from collections import Counter
from itertools import combinations
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZipInfo

from framebench.dataset import checksum, identifier
from framebench.readout.frozen import LINEAGE, A, B, file_json
from framebench.workbench.range_zip import CHUNK, STORAGE_LIMIT
from framebench.workbench.service import Archives

PACK = Path("experiments/video-pack-v1")
CACHE = Path("data/cache/clips")
KINDS = ("favorable", "unfavorable", "unchanged")


def plan(root: Path) -> dict:
    a = Archives(root)
    catalog = a.catalog["validation"]
    lineage = root / LINEAGE / "clips.json"
    if checksum(lineage) != a.inputs["lineage_sha256"]["clips.json"]:
        raise ValueError("changed canonical clip ledger")
    clips = file_json(lineage)
    selection_path = B / "validation_selections.json"
    if checksum(root / selection_path) != a.inputs["files_sha256"][str(selection_path)]:
        raise ValueError("changed validation selections")
    selections = file_json(root / selection_path)
    results = file_json(a.path(A / "results.json"))["slates"]["observations"]
    source = a.inputs["dataset"]
    cases, members, counts = {}, {}, Counter()
    for p, obs in sorted(results.items()):
        lexical = selections["prompts"][p]["lexical"]["ranking"][0]
        fixed = a.fixed
        delta = obs["utility"][lexical] - obs["utility"][fixed]
        kind = (
            "unchanged"
            if fixed == lexical
            else "favorable"
            if delta > 0
            else "unfavorable"
            if delta < 0
            else "neutral"
        )
        if kind not in KINDS or counts[kind] >= 2:
            continue
        if not catalog[p]["complete"]:
            raise ValueError("ineligible validation slate")
        counts[kind] += 1
        choices = {"fixed": fixed, "lexical": lexical}
        ids = {g: catalog[p]["clips"][g] for g in choices.values()}
        cases[p] = {"category": kind, "choices": choices, "clips": ids}
        for g, cid in ids.items():
            clip = clips[cid]
            if clip["model"] != g or clip["id"] != cid or identifier("clip", clip["path"]) != cid:
                raise ValueError("unexpected canonical clip mapping")
            members[cid] = {"generator": g, "canonical_path": clip["path"]}
    if any(counts[k] != 2 for k in KINDS):
        raise ValueError("unexpected illustrative cohort")
    repo, rev = source["repository"], source["revision"]
    return {
        "dataset": source,
        "license": file_json(root / "reports/evidence/provenance.json")["license"],
        "archive_url": f"https://huggingface.co/datasets/{repo}/resolve/{rev}/videos.zip",
        "selection": "First two complete prompt IDs per category, sorted ascending.",
        "cases": cases,
        "members": members,
    }


def validate_member(cid: str, item: dict, info: ZipInfo) -> None:
    path = item["canonical_path"]
    parts = PurePosixPath(path).parts
    if (
        not re.fullmatch(r"clip_[0-9a-f]{24}", cid)
        or cid != identifier("clip", path)
        or len(parts) != 3
        or parts[:2] != ("videos", item["generator"])
        or not re.fullmatch(r"[A-Za-z0-9_.-]+\.mp4", parts[-1])
        or PurePosixPath(path).as_posix() != path
        or ".." in parts
        or "\\" in path
        or info.filename != path
        or info.orig_filename != path
        or stat.S_ISLNK(info.external_attr >> 16)
        or info.flag_bits & 1
        or info.is_dir()
        or info.file_size <= 0
        or info.compress_size <= 0
    ):
        raise ValueError("invalid selected ZIP member")


def select_subset(
    cases: dict,
    infos: dict[str, ZipInfo],
    remaining: int,
    cached: frozenset[str] = frozenset(),
    storage_remaining: int = STORAGE_LIMIT,
) -> tuple[list[str], list[str]]:
    eligible = []
    for size in range(1, len(cases) + 1):
        for subset in combinations(sorted(cases), size):
            ids = sorted({cid for p in subset for cid in cases[p]["clips"].values()})
            # Central directory has already been charged. Allow the maximum local header per clip.
            compressed = sum(
                infos[c].compress_size + 30 + 2 * 65535 for c in ids if c not in cached
            )
            uncompressed = sum(infos[c].file_size for c in ids)
            if (
                len(ids) <= 12
                and compressed <= remaining
                and uncompressed <= min(storage_remaining, STORAGE_LIMIT)
            ):
                diversity = len({cases[p]["category"] for p in subset})
                eligible.append((-diversity, -size, subset, ids))
    if not eligible:
        raise ValueError("no cases fit the registered budgets")
    _, _, chosen, ids = min(eligible)
    return list(chosen), ids


def verify_cached(path: Path, record: dict) -> None:
    if not path.is_file() or path.is_symlink() or path.stat().st_size != record["size"]:
        raise ValueError(f"missing or incorrect cached original: {path.name}")
    sha, crc = hashlib.sha256(), 0
    with path.open("rb") as reader:
        while chunk := reader.read(CHUNK):
            sha.update(chunk)
            crc = zlib.crc32(chunk, crc)
    if sha.hexdigest() != record["sha256"] or f"{crc:08x}" != record["crc32"]:
        raise ValueError(f"incorrect cached original: {path.name}")


def extract(
    z: ZipFile, info: ZipInfo, cid: str, item: dict, cache: Path, expected: dict | None
) -> dict:
    validate_member(cid, item, info)
    dest = cache / (cid + ".mp4")
    if expected and (
        expected["archive_member"] != info.filename
        or expected["size"] != info.file_size
        or expected["crc32"] != f"{info.CRC:08x}"
    ):
        raise ValueError("recorded ZIP member metadata differs")
    if dest.exists() or dest.is_symlink():
        if not expected:
            raise ValueError("unverified existing clip; refusing to replace it")
        verify_cached(dest, expected)
        return expected
    cache.mkdir(parents=True, exist_ok=True)
    if info.file_size > STORAGE_LIMIT:
        raise ValueError("member exceeds local media budget")
    h = hashlib.sha256()
    crc = size = 0
    with tempfile.NamedTemporaryFile(
        dir=cache, prefix=".framebench-", suffix=".partial", delete=False
    ) as tmp:
        path = Path(tmp.name)
        try:
            with z.open(info) as stream:
                while chunk := stream.read(CHUNK):
                    size += len(chunk)
                    if size > info.file_size:
                        raise ValueError("inflated member exceeds declared size")
                    tmp.write(chunk)
                    h.update(chunk)
                    crc = zlib.crc32(chunk, crc)
            if size != info.file_size or crc != info.CRC:
                raise ValueError("member CRC or length mismatch")
            result = {
                "clip_id": cid,
                "generator": item["generator"],
                "archive_member": info.filename,
                "compressed_size": info.compress_size,
                "expected_size": info.file_size,
                "size": size,
                "crc32": f"{crc:08x}",
                "sha256": h.hexdigest(),
                "status": "verified original",
                "verification": "ZIP member CRC-32, length and local SHA-256",
            }
            if expected and result != expected:
                raise ValueError("extracted original differs from verified receipt")
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(path, dest)
            return result
        finally:
            path.unlink(missing_ok=True)


def publisher_record(data: bytes) -> dict:
    matches = [r for r in json.loads(data) if r["path"] == "videos.zip"]
    if len(matches) != 1:
        raise ValueError("publisher has no unique videos.zip")
    row = matches[0]
    lfs = row.get("lfs", {})
    sha = lfs.get("oid")
    if sha is not None and (
        not re.fullmatch(r"[0-9a-f]{64}", sha) or lfs.get("size") != row["size"]
    ):
        raise ValueError("unexpected publisher LFS metadata")
    return {
        "archive_size": row["size"],
        "publisher_lfs_sha256": sha,
        "fingerprint_scope": "Publisher LFS metadata. Full archive hash unverified locally.",
    }
