"""stdlib http.server only -- no framework. Binds to 127.0.0.1, never 0.0.0.0, so this
never leaves the machine. One page, a handful of JSON endpoints; that's the whole
surface."""
from __future__ import annotations
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List

from . import overlay
from .models import MemoryItem

STATIC_DIR = Path(__file__).resolve().parent / "static"


class Handler(BaseHTTPRequestHandler):
    items: List[MemoryItem] = []  # set by serve() before the server starts

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _send_json(self, obj, status: int = 200) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        elif self.path.startswith("/api/items"):
            redacted = "redacted=1" in self.path
            self._send_json([it.to_dict(redacted=redacted) for it in Handler.items])
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path == "/api/decision":
            self._handle_decision()
        elif self.path == "/api/delete-from-source":
            self._handle_delete()
        else:
            self.send_error(404)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length))

    def _handle_decision(self) -> None:
        try:
            body = self._read_json_body()
            entry = overlay.save_decision(
                body["id"], body["decision"], body.get("note"), body.get("corrected_text"),
            )
        except (KeyError, ValueError, json.JSONDecodeError) as e:
            self._send_json({"error": str(e)}, status=400)
            return
        for it in Handler.items:
            if it.id == body["id"]:
                it.decision = entry["decision"]
                it.note = entry["note"]
                it.corrected_text = entry["corrected_text"]
        self._send_json({"ok": True})

    def _handle_delete(self) -> None:
        try:
            body = self._read_json_body()
            overlay.delete_from_source(body["path"], body["confirm_path"])
        except (KeyError, PermissionError, OSError, json.JSONDecodeError) as e:
            self._send_json({"error": str(e)}, status=400)
            return
        self._send_json({"ok": True})

    def _serve_file(self, path: Path, content_type: str) -> None:
        try:
            body = path.read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(items: List[MemoryItem], port: int = 8765) -> None:
    Handler.items = items
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"memory-audit serving at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
