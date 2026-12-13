"""Loopback HTTP adapter for the shared offline workbench operations."""

import json
import re
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from framebench.workbench.service import MissingArtifact, Workbench

STATIC = Path(__file__).with_name("static")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/contemporary.js": ("contemporary.js", "text/javascript"),
    "/app.js": ("app.js", "text/javascript"),
}


def dispatch(
    app: Workbench, method: str, path: str, query: dict, body: dict
) -> tuple[int, dict | list]:
    if method == "GET":
        if path == "/api/datapoint/status":
            try:
                return 200, app.datapoint.availability()
            except MissingArtifact as exc:
                return 200, {
                    key: dict(available=False, reason=str(exc))
                    for key in ("models", "semantic", "replay")
                }
        if path == "/api/datapoint/cases":
            return 200, [asdict(c) for c in app.cases(study="datapoint")]
        if m := re.fullmatch(r"/api/(datapoint|rapidata)/study", path):
            from framebench.workbench.contemporary import results

            return 200, results(app.archives.root, m[1])
        if path == "/api/cases":
            return 200, [asdict(c) for c in app.cases(complete_only=query.get("all") != ["1"])]
        if path == "/api/cases/available":
            return 200, app.available_cases()
        if m := re.fullmatch(r"/api/runs/([0-9a-f]{32})/media", path):
            return 200, app.media(m[1])
        if path == "/api/runs":
            return 200, app.history()
        if path == "/api/study":
            return 200, app.archives.study
        if m := re.fullmatch(r"/api/study/(prompt_[0-9a-f]{24})", path):
            return 200, app.study_prediction(m[1])
        if m := re.fullmatch(r"/api/runs/([0-9a-f]{32})", path):
            return 200, app.get(m[1])
        if m := re.fullmatch(r"/api/clips/(clip_[0-9a-f]{24})", path):
            return 200, {"cached": app.archives.clip(m[1]) is not None}
    elif method == "POST":
        if path == "/api/runs":
            if body.get("study") == "datapoint":
                if set(body) not in (
                    {"study", "policy", "case_id"},
                    {"study", "policy", "prompt"},
                ) or not all(isinstance(x, str) for x in body.values()):
                    raise ValueError("Supply a study, policy and one case or prompt.")
                return 201, app.decide(**body)
            if set(body) not in ({"case_id"}, {"prompt"}) or not isinstance(
                next(iter(body.values())), str
            ):
                raise ValueError("Supply exactly one string field, case_id or prompt.")
            return 201, app.decide(**body)
        if m := re.fullmatch(r"/api/runs/([0-9a-f]{32})/reveal", path):
            if body:
                raise ValueError("Reveal accepts only the existing run ID.")
            return 200, app.reveal(m[1])
    raise KeyError("Unknown endpoint.")


class LocalServer(ThreadingHTTPServer):
    def __init__(self, app: Workbench, port: int) -> None:
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: LocalServer

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'",
        )
        super().end_headers()

    def response(self, status: int, data: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def media(self, cid: str) -> None:
        path = self.server.app.archives.clip(cid)
        if path is None:
            raise KeyError("Metadata only. This clip is not cached locally.")
        with path.open("rb") as stream:
            size = stream.seek(0, 2)
            start, end = 0, size - 1
            header = self.headers.get("Range")
            if header:
                m = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
                if m and (m[1] or m[2]):
                    start = int(m[1]) if m[1] else max(0, size - int(m[2]))
                    end = min(size - 1, int(m[2])) if m[1] and m[2] else size - 1
                if not m or not (m[1] or m[2]) or not 0 <= start <= end < size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
            self.send_response(206 if header else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            if header:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            remaining = end - start + 1
            self.send_header("Content-Length", str(remaining))
            self.end_headers()
            stream.seek(start)
            while remaining:
                chunk = stream.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def handle_request(self, method: str) -> None:
        try:
            hosts = {
                f"127.0.0.1:{self.server.server_port}",
                f"localhost:{self.server.server_port}",
            }
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in hosts or (
                origin and origin not in {"http://" + h for h in hosts}
            ):
                self.response(403, b'{"error":"Loopback requests only."}')
                return
            url = urlsplit(self.path)
            if method == "GET" and url.path in ASSETS:
                file, mime = ASSETS[url.path]
                self.response(200, (STATIC / file).read_bytes(), mime)
                return
            if method == "GET" and (m := re.fullmatch(r"/media/(clip_[0-9a-f]{24})", url.path)):
                run = parse_qs(url.query).get("run", [""])[0]
                if not re.fullmatch(r"[0-9a-f]{32}", run) or not any(
                    r["clip_id"] == m[1] for r in self.server.app.media(run)
                ):
                    raise KeyError("Select and save a decision for this clip.")
                self.media(m[1])
                return
            body = {}
            if method == "POST":
                if self.headers.get_content_type() != "application/json":
                    self.response(415, b'{"error":"Use application/json."}')
                    return
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    raise ValueError("Expected a JSON object of at most 64 KiB.")
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object.")
            status, data = dispatch(self.server.app, method, url.path, parse_qs(url.query), body)
            self.response(status, json.dumps(data, allow_nan=False).encode())
        except (BrokenPipeError, ConnectionResetError):
            return
        except (ValueError, KeyError, MissingArtifact) as exc:
            code = (
                404
                if isinstance(exc, KeyError)
                else 503
                if isinstance(exc, MissingArtifact)
                else 400
            )
            self.response(code, json.dumps({"error": str(exc.args[0])}).encode())

    def do_GET(self) -> None:
        self.handle_request("GET")

    def do_POST(self) -> None:
        self.handle_request("POST")

    def log_message(self, format: str, *args: object) -> None:
        print(
            json.dumps(
                {
                    "event": "workbench_http",
                    "method": self.command,
                    "status": args[1] if len(args) > 1 else HTTPStatus.OK,
                }
            ),
            flush=True,
        )
