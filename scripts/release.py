"""Build and verify deterministic local source exports against reviewed byte allowlists."""

import gzip
import io
import json
import re
import tarfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = "0.2.0"
MODES = ("public-source", "authorized-research")
MEDIA = {"docs/demo/metadata-replay.mp4", "docs/demo/framebench-0.2.mp4"}
INDEX = "DISTRIBUTION.json"


def check_path(name: str) -> None:
    path = Path(name)
    if (
        not name
        or name != path.as_posix()
        or path.is_absolute()
        or ".." in path.parts
        or name == INDEX
        or name.startswith(("experiments/modern-v2/", "experiments/runs/"))
        or ("data" in path.parts and name != "data/README.md")
        or any(
            p.startswith(".") and p not in {".gitignore", ".python-version"} for p in path.parts
        )
        or (path.suffix == ".mp4" and name not in MEDIA)
        or path.suffix
        not in {
            ".py",
            ".toml",
            ".lock",
            ".js",
            ".mjs",
            ".html",
            ".css",
            ".json",
            ".gz",
            ".md",
            ".txt",
            ".pdf",
            ".png",
            ".mp4",
            "",
        }
    ):
        raise ValueError(f"Disallowed path {name}")


def stamp(name: str, blob: bytes) -> bytes:
    """Only version local projects in release copies. Research locks stay byte-identical."""
    if name == "reports/modern-v2/closeout.md":
        # Keep the research text. Name local-only records without broken hyperlinks.
        excluded = rb"(datapoint(?:_baselines|_challengers)?|lexical|../../docs/modern-v2/phase6f)"
        return re.sub(rb"\[([^\]]+)\]\(" + excluded + rb"\.md\)", rb"\1 (checkout only)", blob)
    projects = {
        "pyproject.toml": ("framebench",),
        "uv.lock": ("framebench",),
        "integrations/mcp/pyproject.toml": ("framebench-mcp-environment",),
        "integrations/mcp/uv.lock": ("framebench", "framebench-mcp-environment"),
    }
    for project in projects.get(name, ()):
        key = f'name = "{project}"\nversion = '.encode()
        old = key + b'"0.1.0"'
        if blob.count(old) != 1:
            raise ValueError(f"Unexpected local version in {name}")
        blob = blob.replace(old, key + f'"{VERSION}"'.encode())
    return blob


def payload(mode: str) -> dict[str, bytes]:
    review = json.loads((ROOT / "release/contents.json").read_bytes())
    records = review["common"] | (review["authorized"] if mode == MODES[1] else {})
    items = {}
    for name, digest in sorted(records.items()):
        check_path(name)
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or linked file {name}")
        blob = path.read_bytes()
        if sha256(blob).hexdigest() != digest:
            raise ValueError(f"Review changed file before export: {name}")
        scan = gzip.decompress(blob) if name.endswith(".gz") else blob
        if re.search(
            rb"hf_[a-zA-Z0-9]{25,}|sk-[a-zA-Z0-9_-]{32,}|"
            rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|/Users"
            rb"/[a-zA-Z0-9_.-]+/",
            scan,
        ):
            raise ValueError(f"Potential private data in {name}")
        items[name] = stamp(name, blob)
    manifest = dict(
        version=VERSION,
        mode=mode,
        integration=review["integration"],
        contemporary_fits_included=False,
        cached_videos_included=False,
        transformed_sources={
            n: records[n] for n, b in items.items() if sha256(b).hexdigest() != records[n]
        },
        files={n: dict(bytes=len(b), sha256=sha256(b).hexdigest()) for n, b in items.items()},
    )
    items[INDEX] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    return items


def pack(prefix: str, items: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name, blob in items.items():
            info = tarfile.TarInfo(f"{prefix}/{name}")
            info.size = len(blob)
            tar.addfile(info, io.BytesIO(blob))
    return stream.getvalue()


def verify(file: Path, prefix: str, items: dict[str, bytes]) -> None:
    with tarfile.open(file, "r:gz") as tar:
        if tar.getnames() != [f"{prefix}/{name}" for name in items]:
            raise ValueError("Unexpected archive members or order")
        for member, expected in zip(tar, items.values(), strict=True):
            if not member.isfile() or member.size != len(expected):
                raise ValueError(member.name)
            reader = tar.extractfile(member)
            if reader is None or reader.read() != expected:
                raise ValueError(member.name)


def main() -> None:
    DIST.mkdir(exist_ok=True)
    receipt = {}
    for mode in MODES:
        prefix = f"framebench-{VERSION}-{mode}"
        items = payload(mode)
        file = DIST / (prefix + ".tar.gz")
        data = pack(prefix, items)
        file.write_bytes(data)
        verify(file, prefix, items)
        digest = sha256(file.read_bytes()).hexdigest()
        (DIST / (file.name + ".sha256")).write_text(f"{digest}  {file.name}\n")
        receipt[file.name] = dict(
            sha256=digest,
            bytes=len(data),
            members=len(items),
            index_sha256=sha256(items[INDEX]).hexdigest(),
        )
    output = json.dumps(receipt, indent=2, sort_keys=True)
    (DIST / f"framebench-{VERSION}-distribution.json").write_text(output + "\n")
    print(output)


if __name__ == "__main__":
    main()
