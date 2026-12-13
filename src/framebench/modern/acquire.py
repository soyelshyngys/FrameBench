"""Pinned, byte-bounded Hub metadata retrieval. Never resolve video configurations."""

import configparser
import fcntl
import hashlib
import os
import re
from http.client import HTTPResponse, HTTPSConnection
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from framebench.dataset import json_bytes, save

LIMIT = 250 * 1024**2
TABLE = r"data/(models|responses|prompts|pairs)/(train|test|models)\.parquet"


def token_path() -> Path:
    home = Path(
        os.getenv(
            "HF_HOME", Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache")) / "huggingface"
        )
    )
    return Path(os.getenv("HF_TOKEN_PATH", home / "token"))


def token() -> str:
    path = token_path()
    return (
        os.getenv("HF_TOKEN")
        or os.getenv("HUGGING_FACE_HUB_TOKEN")
        or (path.read_text().strip() if path.is_file() else "")
    )


def datapoint_token(root: Path) -> str:
    """A local alias selects a saved HF login for this dataset only."""
    selector = root / "datapoint-login"
    if (
        not selector.exists()
        or os.getenv("HF_TOKEN")
        or os.getenv("HUGGING_FACE_HUB_TOKEN")
        or os.getenv("HF_TOKEN_PATH")
    ):
        return token()
    config = configparser.ConfigParser(interpolation=None)
    try:
        config.read(token_path().with_name("stored_tokens"))
        return config[selector.read_text().strip()]["hf_token"].strip()
    except (KeyError, configparser.Error):
        raise ValueError("Selected Datapoint login unavailable") from None


def datapoint_tables(source: dict) -> dict:
    expected = {"data/models/models.parquet"} | {
        f"data/{kind}/{part}.parquet"
        for kind in ("prompts", "pairs", "responses")
        for part in ("train", "test")
    }
    tables = {k: v for k, v in source["metadata"].items() if k != "README.md"}
    if (
        set(tables) != expected
        or source["repo"] != "datapointai/text-to-video-human-preferences-326k"
        or source["revision"] != "49295b5d625c04480c92c33a2b4c502bf571110b"
    ):
        raise ValueError("Unexpected Datapoint snapshot or metadata allowlist")
    return tables


def verify(data: bytes, entry: dict) -> str:
    if len(data) != entry["bytes"]:
        raise ValueError("Metadata size mismatch")
    digest = hashlib.sha256(data).hexdigest()
    if "git_blob" in entry:
        blob = f"blob {len(data)}\0".encode() + data
        if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != entry["git_blob"]:
            raise ValueError("Git blob mismatch")
    elif digest != entry["sha256"]:
        raise ValueError("Metadata SHA-256 mismatch")
    return digest


def bounded_read(response: HTTPResponse, size: int, journal: Path, initial: int) -> bytes:
    # Caller holds the acquisition lock. A crash or short read consumes its reservation.
    used = int(journal.read_text()) if journal.exists() else initial
    if used < initial or size <= 0 or used + size > LIMIT:
        raise ValueError("Dataset transfer budget exceeded")
    if (
        response.status != 200
        or response.getheader("Content-Length") != str(size)
        or response.getheader("Transfer-Encoding")
        or response.getheader("Content-Encoding", "identity") != "identity"
    ):
        raise ValueError("Unbounded, encoded or unexpected metadata response")
    save(journal, str(used + size).encode())
    return response.read(size)


def fetch(url: str, size: int, secret: str, journal: Path, initial: int) -> bytes:
    for _ in range(6):
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if (
            parsed.scheme != "https"
            or parsed.port not in (None, 443)
            or not (host == "huggingface.co" or host.endswith((".huggingface.co", ".hf.co")))
        ):
            raise ValueError("Unexpected Hub redirect")
        headers = {"Accept-Encoding": "identity"}
        if host == "huggingface.co" and secret:
            headers["Authorization"] = "Bearer " + secret
        conn = HTTPSConnection(host, timeout=40)
        try:
            target = parsed.path + ("?" + parsed.query if parsed.query else "")
            conn.request("GET", target, headers=headers)
            with conn.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308):
                    url = urljoin(url, response.getheader("Location", ""))
                    continue
                if response.status != 200:
                    raise ValueError(
                        f"Hub HTTP {response.status}. Check access to the pinned source."
                    )
                return bounded_read(response, size, journal, initial)
        finally:
            conn.close()
    raise ValueError("Too many Hub redirects")


def acquire(root: Path, sources: dict, key: str) -> dict:
    source = sources[key]
    base = root / key / source["revision"]
    root.mkdir(exist_ok=True, parents=True)
    initial = sum(s["inventory_bytes"] for s in sources.values())
    journal = root / "reserved-bytes"
    rows = {}
    with (root / "metadata.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tables = datapoint_tables(source) if key == "datapoint" else source["metadata"]
        for name, entry in tables.items():
            if not re.fullmatch(TABLE, name) and name != "README.md":
                raise ValueError("Outside metadata allowlist")
            path = base / name
            cached = path.exists()
            if cached:
                data = path.read_bytes()
            else:
                route = "raw" if name == "README.md" else "resolve"
                url = f"https://huggingface.co/datasets/{source['repo']}/{route}/{source['revision']}/{name}"
                secret = ""
                if source["gate"]:
                    secret = datapoint_token(root) if key == "datapoint" else token()
                if source["gate"] and not secret:
                    raise ValueError("Use an authorized Hugging Face login")
                data = fetch(url, entry["bytes"], secret, journal, initial)
            digest = verify(data, entry)
            if not cached:
                save(path, data)
            rows[name] = {"sha256": digest, "bytes": len(data), "cache_hit": cached}
        result = {
            "source": key,
            "revision": source["revision"],
            "files": rows,
            "cumulative_reserved": int(journal.read_text()) if journal.exists() else initial,
        }
        save(base / "acquisition.json", json_bytes(result))
        return result
