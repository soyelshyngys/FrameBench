"""Offline acquisition, corruption and pre-reveal media checks."""

import io
from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

import pytest

from framebench.dataset import identifier, json_bytes
from framebench.workbench.range_zip import Budget, RangeSource
from framebench.workbench.video_pack import extract, publisher_record, select_subset, verify_cached


class Reply(io.BytesIO):
    def __init__(
        self, body: bytes, status: int, content_range: str, encoding: str = "identity"
    ) -> None:
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Range": content_range, "Content-Encoding": encoding}
        self.count = 0

    def read(self, n: int = -1) -> bytes:
        assert n > 0
        got = super().read(n)
        self.count += len(got)
        return got


@pytest.mark.parametrize(
    "reply",
    [
        Reply(b"ignored", 200, "bytes 0-3/9"),
        Reply(b"wrong", 206, "bytes 1-4/9"),
        Reply(b"wrong", 206, "bytes 0-3/10"),
        Reply(b"wrong", 206, "bytes 0-3/9", "gzip"),
    ],
)
def test_refused_headers_before_any_read(reply: Reply) -> None:
    b = Budget(limit=10)
    stream = RangeSource("https://unused", 9, b, lambda *_: reply)
    with pytest.raises(ValueError):
        stream.read(4)
    assert reply.closed and reply.count == b.record["response_body_bytes"] == 0


def test_truncation_and_retry_share_durable_budget(tmp_path: Path) -> None:
    path = tmp_path / "journal.json"
    replies = iter([Reply(b"ab", 206, "bytes 0-3/9"), Reply(b"abcd", 206, "bytes 0-3/9")])
    stream = RangeSource("http://unused", 9, Budget(path, 6), lambda *_: next(replies))
    with pytest.raises(OSError, match="truncated"):
        stream.read(4)
    assert stream.tell() == 0
    assert stream.read(4) == b"abcd"
    stream = RangeSource(
        "http://unused", 9, Budget(path, 6), lambda *_: pytest.fail("over-budget I/O")
    )
    with pytest.raises(ValueError, match="budget"):
        stream.read(1)
    assert stream.budget.record == {"response_body_bytes": 6, "reserved_bytes": 0, "requests": 2}


def make_zip(member: str, body: bytes) -> bytes:
    f = io.BytesIO()
    with (
        ZipFile(f, "w", ZIP_STORED) as archive,
        archive.open(member, "w", force_zip64=True) as writer,
    ):
        writer.write(body)
    return f.getvalue()


def test_timeout_preserves_reservation_for_unmeasurable_partial_read() -> None:
    class TimeoutReply(Reply):
        def read(self, n: int = -1) -> bytes:
            raise TimeoutError("read timed out")

    b = Budget(limit=5)
    r = TimeoutReply(b"", 206, "bytes 0-3/9")
    with pytest.raises(TimeoutError):
        RangeSource("https://unused", 9, b, lambda *_: r).read(4)
    assert b.remaining == 1 and b.record["response_body_bytes"] == 0


def test_member_crc_cache_and_atomic_failure(tmp_path: Path) -> None:
    member = "videos/toy/toy_1.mp4"
    cid = identifier("clip", member)
    item = {"generator": "toy", "canonical_path": member}
    data = make_zip(member, b"tiny-fixture")
    with ZipFile(io.BytesIO(data.replace(b"tiny-fixture", b"bad!-fixture"))) as z:
        with pytest.raises(BadZipFile, match="CRC"):
            extract(z, z.getinfo(member), cid, item, tmp_path, None)
    assert list(tmp_path.iterdir()) == []
    with ZipFile(io.BytesIO(data)) as z:
        record = extract(z, z.getinfo(member), cid, item, tmp_path, None)
        assert extract(z, z.getinfo(member), cid, item, tmp_path, record) == record
        (tmp_path / (cid + ".mp4")).write_bytes(b"different!!!")
        with pytest.raises(ValueError, match="incorrect cached"):
            verify_cached(tmp_path / (cid + ".mp4"), record)
        with pytest.raises(ValueError, match="incorrect cached"):
            extract(z, z.getinfo(member), cid, item, tmp_path, record)


@pytest.mark.parametrize("path", ["../toy.mp4", "videos/../toy.mp4", "/videos/toy/test.mp4"])
def test_invalid_member_paths(tmp_path: Path, path: str) -> None:
    with (
        ZipFile(io.BytesIO(make_zip(path, b"payload"))) as z,
        pytest.raises(ValueError, match="invalid selected"),
    ):
        extract(
            z,
            z.getinfo(path),
            identifier("clip", path),
            {"generator": "toy", "canonical_path": path},
            tmp_path,
            None,
        )
    assert not list(tmp_path.iterdir())


def test_deterministic_reduction_preserves_categories() -> None:
    cases = {}
    infos = {}
    for p, category in enumerate(
        ("favorable", "favorable", "unfavorable", "unfavorable", "unchanged", "unchanged")
    ):
        key = str(p)
        info = ZipInfo(key)
        info.compress_size = info.file_size = 100
        infos[key] = info
        cases[key] = {"category": category, "clips": {"model": key}}
    assert select_subset(cases, infos, 3 * (30 + 2 * 65535 + 100)) == (
        ["0", "2", "4"],
        ["0", "2", "4"],
    )
    assert select_subset(cases, infos, 30 + 2 * 65535 + 100, frozenset({"0", "2"})) == (
        ["0", "2", "4"],
        ["0", "2", "4"],
    )
    assert select_subset(cases, infos, 1024**2, storage_remaining=300)[0] == ["0", "2", "4"]


def test_publisher_digest_only_uses_lfs_pointer() -> None:
    rec = {"path": "videos.zip", "size": 12, "oid": "git-id", "xetHash": "xet-id"}
    assert publisher_record(json_bytes([rec]))["publisher_lfs_sha256"] is None
    rec["lfs"] = {"oid": "a" * 64, "size": 12}
    assert publisher_record(json_bytes([rec]))["publisher_lfs_sha256"] == "a" * 64


def test_selective_zip64_reads_beyond_four_gib(tmp_path: Path) -> None:
    # Place the small fixture at a large logical offset. Allocate only the real fixture bytes.
    offset = 2**32 + 123

    class Tail(io.BytesIO):
        def tell(self) -> int:
            return offset + super().tell()

        def seek(self, pos: int, whence: int = 0) -> int:
            return offset + super().seek(pos - offset if whence == 0 else pos, whence)

    tail = Tail()
    member = "videos/toy/toy_1.mp4"
    excluded = b"unrequested-payload" * 8192
    with ZipFile(tail, "w") as archive:
        archive.writestr(member, b"selected payload")
        archive.writestr("videos/toy/toy_2.mp4", excluded)
    data = tail.getvalue()
    size = offset + len(data)
    lo = offset + data.index(excluded)

    def fetch(_url: str, headers: dict) -> Reply:
        start, end = map(int, headers["Range"].removeprefix("bytes=").split("-"))
        assert start >= offset and (end < lo or start >= lo + len(excluded))
        body = data[start - offset : end + 1 - offset]
        return Reply(body, 206, f"bytes {start}-{end}/{size}")

    with ZipFile(RangeSource("https://unused", size, Budget(limit=4096), fetch)) as archive:
        cid = identifier("clip", member)
        r = extract(
            archive,
            archive.getinfo(member),
            cid,
            {"generator": "toy", "canonical_path": member},
            tmp_path,
            None,
        )
    assert r["size"] == len(b"selected payload")
