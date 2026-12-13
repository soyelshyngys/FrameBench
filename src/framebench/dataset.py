"""Lossless row lineage and dimension-specific consensus for the pinned CSV."""

import csv
import hashlib
import json
import math
import os
import shutil
import tempfile
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path, PurePosixPath
from urllib.request import urlopen

from framebench.rewardbench import verified_csv

DIMS = ("VQ", "MQ", "TA", "Overall")
FIELDS = (
    "path_A",
    "path_B",
    "A_model",
    "B_model",
    "prompt",
    *DIMS,
    "fps_A",
    "num_frames_A",
    "fps_B",
    "num_frames_B",
)
FLIP = {"A": "B", "B": "A", "same": "same", "": ""}


def json_bytes(value: object) -> bytes:
    return (
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        + "\n"
    ).encode()


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path: Path, data: bytes) -> None:
    """Publish a whole file atomically, including on retry."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def identifier(kind: str, *parts: str) -> str:
    return kind + "_" + hashlib.sha256(json_bytes(parts)).hexdigest()[:24]


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def acquire(target: Path, source: Mapping[str, str]) -> None:
    """Use a verified local file or atomically acquire only the pinned CSV."""
    if target.exists():
        with verified_csv(target, source["sha256"]):
            return
    filename = source["filename"]
    if Path(filename).name != filename or not filename.endswith(".csv"):
        raise ValueError("Expected a metadata CSV filename")
    url = f"https://huggingface.co/datasets/{source['repository']}/resolve/{source['revision']}/{filename}"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            with urlopen(url, timeout=60) as response:
                shutil.copyfileobj(response, stream)
            stream.close()
            with verified_csv(tmp, source["sha256"]):
                # A concurrent fetch cannot replace an existing raw file.
                try:
                    os.link(tmp, target)
                except FileExistsError:
                    with verified_csv(target, source["sha256"]):
                        pass
        finally:
            tmp.unlink(missing_ok=True)


@dataclass(frozen=True)
class Clip:
    id: str
    model: str
    model_id: str
    path: str
    fps: float
    frames: int


@dataclass(frozen=True)
class Row:
    id: str
    record: int
    prompt_id: str
    comparison: str
    left: Clip
    right: Clip
    swapped: bool
    labels: tuple[str, ...]

    def raw_labels(self) -> tuple[str, ...]:
        return tuple(FLIP[x] for x in self.labels) if self.swapped else self.labels


@dataclass
class Dataset:
    rows: list[Row]
    prompts: dict[str, str]
    clips: dict[str, Clip]


@cache
def parse_clip(model: str, path: str, fps_text: str, frames_text: str) -> Clip:
    if not model.strip() or model != model.strip() or not path.strip():
        raise ValueError("empty or ambiguous model/path")
    parsed = PurePosixPath(path)
    if (
        parsed.is_absolute()
        or ".." in parsed.parts
        or str(parsed) != path
        or parsed.suffix != ".mp4"
    ):
        raise ValueError(f"invalid clip path {path!r}")
    fps, frames = float(fps_text), float(frames_text)
    if not math.isfinite(fps) or fps <= 0 or not frames.is_integer() or frames <= 0:
        raise ValueError(f"invalid fps/frame count {fps_text!r}/{frames_text!r}")
    return Clip(
        identifier("clip", path), model, identifier("model", model), path, fps, int(frames)
    )


def load_dataset(path: Path, digest: str) -> Dataset:
    rows: list[Row] = []
    prompts: dict[str, str] = {}
    clips: dict[str, Clip] = {}
    repeats: Counter[str] = Counter()
    with verified_csv(path, digest) as stream:
        reader = csv.DictReader(stream, strict=True)
        if sorted(reader.fieldnames or []) != sorted(FIELDS):
            raise ValueError(f"unexpected CSV schema {reader.fieldnames}")
        for number, raw in enumerate(reader, start=1):
            try:
                if None in raw or None in raw.values():
                    raise ValueError("wrong number of fields")
                prompt = raw["prompt"]
                if not normalize(prompt):
                    raise ValueError("empty prompt")
                labels = tuple(raw[d] for d in DIMS)
                if any(label not in FLIP for label in labels):
                    raise ValueError(f"invalid preference {labels}")
                a, b = (
                    parse_clip(
                        raw[f"{s}_model"],
                        raw[f"path_{s}"],
                        raw[f"fps_{s}"],
                        raw[f"num_frames_{s}"],
                    )
                    for s in "AB"
                )
                if a.id == b.id:
                    raise ValueError("self-comparison of identical clip")
                for clip in (a, b):
                    if clips.setdefault(clip.id, clip) != clip:
                        raise ValueError(f"inconsistent clip metadata {clip.path}")
                pid = identifier("prompt", prompt)
                prompts[pid] = prompt
                swap = (a.model, a.path) > (b.model, b.path)
                left, right = (b, a) if swap else (a, b)
                pair = identifier("pair", *sorted((a.id, b.id)))
                fingerprint = identifier("raw", *(raw[k] for k in FIELDS))
                repeats[fingerprint] += 1
                rid = identifier("row", fingerprint, str(repeats[fingerprint]))
                rows.append(
                    Row(
                        rid,
                        number,
                        pid,
                        pair,
                        left,
                        right,
                        swap,
                        tuple(FLIP[x] for x in labels) if swap else labels,
                    )
                )
            except ValueError as exc:
                raise ValueError(f"CSV record {number}: {exc}") from exc
    if not rows:
        raise ValueError("empty dataset")
    return Dataset(rows, prompts, clips)


def annotations(rows: Sequence[Row]) -> Iterator[tuple[list[Row], tuple[str | None, ...]]]:
    """One contribution per prompt/pair/dimension. None denotes a conflict."""
    pairs: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in rows:
        pairs[row.prompt_id, row.comparison].append(row)
    for key in sorted(pairs):
        records = pairs[key]
        consensus: list[str | None] = []
        for votes in zip(*(r.labels for r in records), strict=True):
            present = set(votes) - {""}
            consensus.append(None if len(present) > 1 else next(iter(present), ""))
        yield records, tuple(consensus)
