"""Plan, selectively acquire, or offline-verify the historical video pack."""

import argparse
import fcntl
import json
import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from framebench.dataset import checksum, identifier, json_bytes, save
from framebench.readout.frozen import file_json
from framebench.workbench.range_zip import (
    STORAGE_LIMIT,
    TRANSFER_LIMIT,
    Budget,
    RangeSource,
    response,
)
from framebench.workbench.video_pack import (
    CACHE,
    PACK,
    extract,
    plan,
    publisher_record,
    select_subset,
    validate_member,
    verify_cached,
)

ROOT = Path(__file__).resolve().parents[1]


def acquire(root: Path, selection: dict) -> dict:
    dataset = selection["dataset"]
    url = selection["archive_url"]
    pinned = file_json(root / "reports/evidence/provenance.json")["source"]
    base = f"https://huggingface.co/datasets/{pinned['repository']}/resolve/{pinned['revision']}/videos.zip"
    if dataset != pinned or url != base or len(selection["members"]) > 12:
        raise ValueError("unregistered archive or member count")
    dest = root / PACK / "originals.json"
    previous = file_json(dest) if dest.exists() else {}
    if previous and previous["selection_sha256"] != checksum(root / PACK / "selection.json"):
        raise ValueError("selection differs from existing acquisition")
    if previous.get("complete") and all(
        (root / CACHE / (cid + ".mp4")).exists() for cid in previous["clips"]
    ):
        check(root, selection, previous)
        return previous
    api = f"https://huggingface.co/api/datasets/{pinned['repository']}/tree/{pinned['revision']}"
    with response(api, {"Accept-Encoding": "identity"}) as res:
        blob = res.read(512 * 1024 + 1)
        if len(blob) > 512 * 1024:
            raise ValueError("publisher metadata exceeded bound")
    published = publisher_record(blob)
    if previous and any(previous[k] != v for k, v in published.items()):
        raise ValueError("publisher archive metadata differs from the acquisition receipt")
    # A completed receipt is the reference for rebuilding a cache in another checkout.
    write_receipt = (
        root / "data/cache/video-pack-acquisition.json" if previous.get("complete") else dest
    )
    budget = Budget(root / "data/cache/video-pack-transfer.json")
    remote = RangeSource(url, published["archive_size"], budget)
    if remote.read(4) != b"PK\x03\x04":
        raise ValueError("guarded probe did not return ZIP signature")
    with ZipFile(remote) as z:
        members = selection["members"]
        infos = {cid: z.getinfo(item["canonical_path"]) for cid, item in members.items()}
        for cid, item in members.items():
            validate_member(cid, item, infos[cid])
            if z.namelist().count(infos[cid].filename) != 1:
                raise ValueError("duplicate selected archive name")
        cached = set()
        for cid, record in previous.get("clips", {}).items():
            file = root / CACHE / (cid + ".mp4")
            if file.exists() or file.is_symlink():
                verify_cached(file, record)
                cached.add(cid)
        candidates = selection["cases"]
        if previous:
            candidates = {p: candidates[p] for p in previous["included_cases"]}
        # Interrupted processes can leave private staging files. Count them toward the ceiling.
        stranded = sum(f.stat().st_size for f in (root / CACHE).glob(".framebench-*.partial"))
        cases, ids = select_subset(
            candidates, infos, budget.remaining, frozenset(cached), STORAGE_LIMIT - stranded
        )
        if previous and previous["included_cases"] != cases:
            raise ValueError("budget no longer supports the originally selected pack")
        receipt = {
            "dataset": dataset,
            "license": selection["license"],
            "archive_url": url,
            **published,
            "selection_sha256": checksum(root / PACK / "selection.json"),
            "included_cases": cases,
            "archive_directory_entries": len(z.infolist()),
            "guarded_probe": {
                "status": 206,
                "content_range": f"bytes 0-3/{remote.size}",
                "encoding": "identity",
                "zip_signature": "504b0304",
            },
            "clips": previous.get("clips", {}),
            "complete": False,
        }
        print(
            json.dumps(
                {
                    "event": "selected",
                    "cases": len(cases),
                    "members": len(ids),
                    "compressed_bytes": sum(infos[c].compress_size for c in ids),
                    "local_bytes": sum(infos[c].file_size for c in ids),
                }
            ),
            flush=True,
        )
        for cid in ids:
            receipt["clips"][cid] = extract(
                z, infos[cid], cid, members[cid], root / CACHE, receipt["clips"].get(cid)
            )
            receipt["transfer"] = budget.record.copy()
            save(write_receipt, json_bytes(receipt))
        receipt.update(
            complete=True,
            local_media_bytes=sum(v["size"] for v in receipt["clips"].values()),
            derivatives=[],
        )
        save(write_receipt, json_bytes(receipt))
    check(root, selection, receipt)
    return receipt


def check(root: Path, selection: dict, receipt: dict) -> None:
    ids = {c for p in receipt["included_cases"] for c in selection["cases"][p]["clips"].values()}
    media_bytes = sum(r["size"] for r in receipt["clips"].values())
    transfer = receipt["transfer"]
    if (
        not receipt["complete"]
        or ids != receipt["clips"].keys()
        or len(ids) > 12
        or receipt["dataset"] != selection["dataset"]
        or receipt["archive_url"] != selection["archive_url"]
        or receipt["local_media_bytes"] != media_bytes
        or media_bytes > STORAGE_LIMIT
        or transfer["response_body_bytes"] + transfer["reserved_bytes"] > TRANSFER_LIMIT
        or receipt["selection_sha256"] != checksum(root / PACK / "selection.json")
    ):
        raise ValueError("incomplete or mismatched pack")
    for cid, r in receipt["clips"].items():
        item = selection["members"][cid]
        if (
            r["archive_member"] != item["canonical_path"]
            or cid != r["clip_id"]
            or identifier("clip", r["archive_member"]) != cid
            or r["generator"] != item["generator"]
            or r["size"] != r["expected_size"]
        ):
            raise ValueError("member identity differs")
        verify_cached(root / CACHE / (cid + ".mp4"), r)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["plan", "acquire", "verify"])
    args = parser.parse_args()
    selection_path = ROOT / PACK / "selection.json"
    if args.stage == "plan":
        save(selection_path, json_bytes(plan(ROOT)))
        return
    selection = file_json(selection_path)
    if args.stage == "acquire":
        lock = ROOT / "data/cache/video-pack.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        with lock.open("a") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            receipt = acquire(ROOT, selection)
    else:
        receipt = file_json(ROOT / PACK / "originals.json")
        check(ROOT, selection, receipt)
    print(
        json.dumps(
            {
                "event": "verified",
                "clips": len(receipt["clips"]),
                "local_media_bytes": receipt["local_media_bytes"],
                "archive_response_body_bytes": receipt["transfer"]["response_body_bytes"],
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, BadZipFile, KeyError) as exc:
        sys.exit(str(exc))
