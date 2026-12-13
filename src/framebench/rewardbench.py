"""Read a byte-verified VideoGen-RewardBench metadata snapshot."""

import csv
import hashlib
import io
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO


@dataclass(frozen=True)
class SnapshotSummary:
    sha256: str
    rows: int
    distinct_prompt_strings: int
    distinct_models: int
    overall_labels: dict[str, int]


@contextmanager
def verified_csv(path: Path, expected_sha256: str) -> Iterator[TextIO]:
    """Yield a text view of the same descriptor whose bytes were verified."""
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != expected_sha256:
            raise ValueError(
                f"SHA-256 mismatch for {path}: expected {expected_sha256}, got {digest}"
            )
        source.seek(0)
        with io.TextIOWrapper(source, encoding="utf-8-sig", newline="") as stream:
            yield stream


def verify_snapshot(path: Path, expected_sha256: str) -> SnapshotSummary:
    """Verify the input bytes before interpreting any human preference labels."""
    prompts: set[str] = set()
    models: set[str] = set()
    overall: Counter[str] = Counter()
    with verified_csv(path, expected_sha256) as stream:
        for row in csv.DictReader(stream):
            prompts.add(row["prompt"])
            models.update((row["A_model"], row["B_model"]))
            overall[row["Overall"]] += 1
    return SnapshotSummary(
        expected_sha256, overall.total(), len(prompts), len(models), dict(overall)
    )
