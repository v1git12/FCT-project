"""Run: python -m amie.webapp [--in out/embeddings.jsonl] [--port 8000]

Local screening page. Binds to 127.0.0.1 only; there is no authentication, so do not expose it.
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from amie.step5_indexing.__main__ import load_index
from amie.step6_hybrid import HybridEngine
from amie.webapp.page import PAGE

MAX_QUERY = 200
CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'"
)


def make_handler(engine: HybridEngine) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: object) -> None:
            self._send(code, json.dumps(obj).encode(), "application/json")

        def do_GET(self) -> None:
            url = urlparse(self.path)
            if url.path == "/":
                self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            elif url.path == "/api/screen":
                qs = parse_qs(url.query)
                q = (qs.get("q", [""])[0]).strip()
                if not q or len(q) > MAX_QUERY:
                    return self._json(400, {"error": f"query must be 1-{MAX_QUERY} characters"})
                try:
                    t = float(qs.get("threshold", ["0.6"])[0])
                except ValueError:
                    return self._json(400, {"error": "threshold must be a number"})
                if not 0.0 <= t <= 1.0:
                    return self._json(400, {"error": "threshold must be between 0 and 1"})
                res = engine.screen(q, k=10, threshold=t)
                self._send(200, res.model_dump_json().encode(), "application/json")
            else:
                self._json(404, {"error": "not found"})

        def log_message(self, fmt: str, *args: object) -> None:
            # Never log the request line: it contains the client name being screened.
            sys.stderr.write(f"{self.address_string()} {self.command} {urlparse(self.path).path}\n")

    return Handler


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.webapp")
    ap.add_argument("--in", dest="src", type=Path, default=Path("out/embeddings.jsonl"))
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    if not args.src.is_file():
        print(f"error: {args.src} not found (run steps 1-4 first)", file=sys.stderr)
        return 2
    try:
        engine = HybridEngine.from_index(load_index(args.src))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    server = HTTPServer(("127.0.0.1", args.port), make_handler(engine))
    print(f"AMIE screening page: http://127.0.0.1:{args.port}/  ({len(engine.index.chunks)} chunks)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
