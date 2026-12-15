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


def restore_release(manifest: dict) -> None:
    """Validate the documentation update, then reconstruct the v0.3.0 release."""
    previous = manifest.pop("maintenance")
    edited = {
        "README.md",
        "docs/distribution.md",
        "portfolio/site/pages.js",
        "portfolio/site/site.js",
        "tests/test_public.py",
    }
    if set(previous) != edited | {"scripts/check_public.py"}:
        raise ValueError("Unexpected maintenance paths")

    # The verifier checks its own entry on disk. Including that entry in
    # the digest stored here would make the digest depend on itself.
    files = manifest["files"]
    current = json.dumps({name: files[name] for name in edited}, sort_keys=True).encode()
    if hashlib.sha256(current).hexdigest() != (
        "924669c069741a17afe69b687b13480ebb7abce2152e71e259e347a96a4772cf"
    ):
        raise ValueError("Maintenance edits changed")

    files.update(previous)
    release = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    if hashlib.sha256(release).hexdigest() != (
        "57324b2414d86ae087cdb447f99c550e6a0b08728d24e7e80831c533241cdc75"
    ):
        raise ValueError("Release inventory changed")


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

    if "maintenance" in manifest:
        restore_release(manifest)

    # Reverse just the publication edits to authenticate every other entry against
    # the independently reviewed archive, including screenshots and footage exclusions.
    prior = manifest.pop("pre_publication")
    if set(prior) != EDITED:
        raise ValueError("Unexpected publication changes")

    if manifest.get("version") == "0.3.0":
        # Restore the independently reviewed update before checking the website
        # and the original public research distribution. The verifier is itself
        # reviewed in Git and checked against its current manifest entry above.
        publication = manifest.pop("publication")
        docs = {"README.md", "docs/case_study.md", "docs/distribution.md"}
        if set(publication) != docs | {"scripts/check_public.py"}:
            raise ValueError("Unexpected publication paths")
        published = json.dumps({k: files[k] for k in docs}, sort_keys=True).encode()
        if hashlib.sha256(published).hexdigest() != (
            "ffcfb389ad7e5d4001de5162dacc7f68fadaf62d563f6a07535da089a9e64504"
        ):
            raise ValueError("Publication documentation changed")
        files.update(publication)
        reviewed = dict(manifest, pre_publication=prior)
        snapshot = (json.dumps(reviewed, sort_keys=True, indent=2) + chr(10)).encode()
        if hashlib.sha256(snapshot).hexdigest() != (
            "9ee656a7bd1bf115b5df92d4b531ed559244a85297cddefe85d0bf8c2f75c2de"
        ):
            raise ValueError("Reviewed website inventory changed")

        changes = manifest.pop("website")
        updated = set(changes["added"]) | set(changes["previous"])
        replaced = {"README.md", "docs/case_study.md", "scripts/check_public.py"}
        if set(changes) != {"previous", "added"} or set(changes["previous"]) != replaced:
            raise ValueError("Unexpected base changes")
        # This verifier contains its own trust anchor. Validate its file entry above
        # and review the script itself against the independent update sidecar.
        additions = {k: files[k] for k in updated if k != "scripts/check_public.py"}
        site_hash = hashlib.sha256(json.dumps(additions, sort_keys=True).encode()).hexdigest()
        if site_hash != "2d09bb81a97d789c33369b23dd55d0a5655118d0cd0eee75b6e2f6b6cf557751":
            raise ValueError("Website inventory changed")
        for name in changes["added"]:
            del files[name]
        files.update(changes["previous"])
        manifest["version"] = "0.2.0"
        previous = dict(manifest, pre_publication=prior)
        archived = (json.dumps(previous, sort_keys=True, indent=2) + chr(10)).encode()
        if hashlib.sha256(archived).hexdigest() != (
            "d0419fae587704c6d7798ad849b95407b6fffaa89dfd2ebf1b11c2cea68f468a"
        ):
            raise ValueError("Frozen v0.2.0 inventory changed")

    for name in ADDED:
        del files[name]
    files.update(prior)
    original = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    if hashlib.sha256(original).hexdigest() != REVIEWED:
        raise ValueError("Reviewed inventory changed")
    print(f"Verified {len(paths)} payloads from {len(files)} originals plus publication edits")


if __name__ == "__main__":
    verify(ROOT)
