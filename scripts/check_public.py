"""Verify a clean public checkout before installing anything. Standard library only."""

import gzip
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = "DISTRIBUTION.json"
REVIEWED = "b1cb28293db1cb57621176f0e625e0857085cab85fa594e66d4c4295ffd3eddf"
ADDED = {".github/workflows/ci.yml", "scripts/check_public.py", "tests/test_public.py"}
EDITED = {"README.md", "docs/distribution.md", "scripts/datapoint_challengers.py"}
# Scan decoded evidence too. Report only the path, never a possible secret.
SENSITIVE = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    rb"|(?:gh[pousr]_|github_pat_|hf_|sk-(?:proj-)?)[\w-]{20,}"
    rb"|(?:AKIA|ASIA)[A-Z0-9]{16}"
    rb"|https?://[^\s/:@]+:[^\s/@]+@"
    rb"|(?i:authorization[\"']?\s*[:=]\s*[\"']?(?:bearer|basic)\s+[\w.+/=-]{12,})"
    rb"|(?i:\b(?:api[_-]?key|password|client_secret|access_token|refresh_token)"
    rb"""["']?\s*[:=]\s*["'][^"'\s]{12,}["'])"""
    rb'|(?i:"(?:annotator|rater|worker|respondent|participant|judge)_?id"\s*:)'
    rb"|(?i:[?&](?:x-amz-signature|x-goog-signature|access_token)=)"
)


def scan(name: str, raw: bytes) -> None:
    if name.endswith(".gz"):
        raw = gzip.decompress(raw)
    if SENSITIVE.search(raw):
        raise ValueError(f"Possible credential or identifier in {name}")


def verify(root: Path) -> None:
    paths = {}
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if rel.parts[0] == ".git":
            continue
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            raise ValueError(f"Unexpected link or special file {rel}")
        if path.is_file():
            paths[rel.as_posix()] = path

    raw = paths.pop(INDEX).read_bytes()
    scan(INDEX, raw)
    manifest = json.loads(raw)
    files = manifest["files"]
    if files.keys() != paths.keys():
        raise ValueError(f"Unexpected or missing files {sorted(files.keys() ^ paths.keys())}")

    # Reverse just the publication edits to authenticate every other entry against
    # the independently reviewed archive, including screenshots and footage exclusions.
    prior = manifest.pop("pre_publication")
    if set(prior) != EDITED:
        raise ValueError("Unexpected publication changes")
    allowed = set(paths) | {INDEX}
    for name, path in paths.items():
        data = path.read_bytes()
        if files[name] != {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}:
            raise ValueError(f"Content mismatch in {name}")
        scan(name, data)
        if name.endswith(".md"):
            for target in re.findall(r"\]\(([^)]+)\)", data.decode()):
                if "://" in target or target.startswith("#"):
                    continue
                dest = (path.parent / target.split("#")[0]).resolve()
                if (
                    not dest.is_relative_to(root)
                    or dest.relative_to(root).as_posix() not in allowed
                ):
                    raise ValueError(f"Missing documentation target in {name}")

    for name in ADDED:
        del files[name]
    files.update(prior)
    original = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    if hashlib.sha256(original).hexdigest() != REVIEWED:
        raise ValueError("Reviewed inventory changed")
    print(f"Verified {len(paths)} payloads from {len(files)} originals plus publication edits")


if __name__ == "__main__":
    verify(ROOT)
