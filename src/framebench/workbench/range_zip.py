"""A seekable, metered exact-range source for stdlib ZIP64 processing."""

import io
import json
import re
from collections.abc import Callable
from http.client import IncompleteRead
from pathlib import Path
from typing import BinaryIO
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from framebench.dataset import json_bytes, save

TRANSFER_LIMIT = 250 * 1024**2
STORAGE_LIMIT = 500 * 1024**2
CHUNK = 1024**2


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def response(url: str, headers: dict[str, str]) -> BinaryIO:
    """Follow official HTTPS redirects without consuming or recording redirect bodies."""
    opener = build_opener(NoRedirect())
    for _ in range(6):
        u = urlsplit(url)
        host = u.hostname or ""
        if u.scheme != "https" or not any(
            host == h or host.endswith("." + h) for h in ("huggingface.co", "hf.co")
        ):
            raise ValueError("unexpected publisher redirect host")
        try:
            return opener.open(Request(url, headers=headers), timeout=45)
        except HTTPError as exc:
            with exc:
                if exc.code not in (301, 302, 303, 307, 308) or not exc.headers.get("Location"):
                    raise OSError(f"publisher returned HTTP {exc.code}") from None
                url = urljoin(url, exc.headers["Location"])
    raise ValueError("too many publisher redirects")


class Budget:
    """Reserve an entire range before I/O. A crashed read remains charged in the journal."""

    def __init__(self, path: Path | None = None, limit: int = TRANSFER_LIMIT) -> None:
        self.path = path
        self.limit = min(limit, TRANSFER_LIMIT)
        self.record = (
            json.loads(path.read_bytes())
            if path and path.exists()
            else {"response_body_bytes": 0, "reserved_bytes": 0, "requests": 0}
        )
        if any(type(v) is not int or v < 0 for v in self.record.values()):
            raise ValueError("invalid transfer journal")

    @property
    def remaining(self) -> int:
        return self.limit - self.record["response_body_bytes"] - self.record["reserved_bytes"]

    def flush(self) -> None:
        if self.path:
            save(self.path, json_bytes(self.record))

    def reserve(self, n: int) -> None:
        if n > self.remaining:
            raise ValueError("archive transfer budget exceeded")
        self.record["reserved_bytes"] += n
        self.record["requests"] += 1
        self.flush()

    def settle(self, n: int, actual: int) -> None:
        self.record["reserved_bytes"] -= n
        self.record["response_body_bytes"] += actual
        self.flush()


class RangeSource(io.RawIOBase):
    def __init__(self, url: str, size: int, budget: Budget, fetch: Callable = response) -> None:
        if size <= 0:
            raise ValueError("unknown archive size")
        self.url, self.size, self.budget, self.fetch = url, size, budget, fetch
        self.pos = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        base = (0, self.pos, self.size)[whence]
        if base + offset < 0:
            raise OSError("seek before archive")
        self.pos = base + offset
        return self.pos

    def read(self, size: int = -1) -> bytes:
        n = max(0, self.size - self.pos) if size < 0 else max(0, min(size, self.size - self.pos))
        if not n:
            return b""
        if n > 16 * CHUNK:
            raise ValueError("oversized ZIP directory or member read")
        start, end = self.pos, self.pos + n - 1
        self.budget.reserve(n)
        actual = 0
        uncertain = 0
        try:
            # Use a per-interval resolver URL to avoid cached redirects signed for another range.
            with self.fetch(
                f"{self.url}?framebench_range={start}-{end}",
                {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"},
            ) as res:
                if res.status != 206:
                    raise ValueError(f"expected HTTP 206, received {res.status}; body not read")
                if res.headers.get("Content-Range") != f"bytes {start}-{end}/{self.size}":
                    raise ValueError("incorrect Content-Range; body not read")
                if res.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise ValueError("unexpected range encoding")
                length = res.headers.get("Content-Length")
                if length is not None and (not re.fullmatch(r"\d+", length) or int(length) != n):
                    raise ValueError("incorrect range length")
                data = bytearray()
                while actual < n:
                    block_size = min(CHUNK, n - actual)
                    try:
                        chunk = res.read(block_size)
                    except IncompleteRead as exc:
                        actual += len(exc.partial)
                        raise OSError("truncated archive range") from None
                    except OSError:
                        # A transport failure can hide a partial block. Keep its reservation
                        # charged across retries without counting it as a measured body.
                        uncertain = block_size
                        raise
                    if not chunk:
                        raise OSError("truncated archive range")
                    actual += len(chunk)
                    data.extend(chunk)
            self.pos += n
            return bytes(data)
        finally:
            self.budget.settle(n - uncertain, actual)
