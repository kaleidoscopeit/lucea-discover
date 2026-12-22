"""HTTP entry point for Lucea Discover and its local indexing worker."""

import mimetypes
import os
import threading
from contextlib import closing
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import api
from core import open_db
from session_store import get as get_session
from session_store import run_reaper

ROOT = Path(os.environ.get("LUCEA_ARCHIVE", "/archive"))
DB = Path(os.environ.get("LUCEA_DB", "/data/core.sqlite"))
SESSIONS = {}


class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def log_request(self, code="-", size="-"):
        # Search terms remain useful in access logs. Other query strings can
        # contain file tokens or document paths and are omitted.
        try:
            url = urlsplit(self.path)
            target = url.path
            if url.path == "/api/search":
                query = parse_qs(url.query, keep_blank_values=True).get("q", [])
                if query:
                    target += "?" + urlencode([("q", value) for value in query])
        except ValueError:
            target = "[invalid path]"
        self.log_message('"%s %s" %s %s', self.command, target, str(code), str(size))

    def log_error(self, format, *args):
        # Standard parsing errors can embed the entire raw request line.
        self.log_message("HTTP request error")

    def session(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            token = cookie["lucea"].value
            return get_session(SESSIONS, token)
        except (KeyError, ValueError):
            pass
        return None

    def do_GET(self):
        route = urlsplit(self.path).path
        if route.startswith("/api/"):
            api.handle(self, ROOT, DB, SESSIONS)
            return
        static_root = Path(os.environ.get("LUCEA_STATIC", "/app/static")).resolve()
        if route == "/" or route.startswith("/assets/") or route == "/favicon.svg":
            target = (static_root / ("index.html" if route == "/" else route.lstrip("/"))).resolve()
            if target.is_relative_to(static_root) and target.is_file():
                content = target.read_bytes()
                self.send_response(200)
                self.send_header(
                    "Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                )
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
                )
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(content)
                return
        self.send_error(404)

    def do_POST(self):
        if urlsplit(self.path).path.startswith("/api/"):
            api.handle(self, ROOT, DB, SESSIONS)
            return
        self.send_error(404)


if __name__ == "__main__":
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(open_db(DB)) as db:
        from lucea_engine.local import init

        init(db)
    from lucea_engine.runner import run

    threading.Thread(target=run, args=(DB, ROOT), daemon=True).start()
    threading.Thread(target=run_reaper, args=(SESSIONS,), daemon=True).start()
    ThreadingHTTPServer(
        (os.environ.get("LUCEA_BIND", "127.0.0.1"), int(os.environ.get("LUCEA_PORT", "8080"))), Handler
    ).serve_forever()
