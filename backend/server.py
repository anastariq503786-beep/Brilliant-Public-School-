import json
import mimetypes
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict
from urllib.parse import parse_qs, unquote, urlparse

from backend.auth import AuthError, parse_cookies, verify_session_token
from backend.config import DEFAULT_HOST, DEFAULT_PORT, FRONTEND_DIR, SESSION_COOKIE_NAME, UPLOAD_DIR
from backend.database import init_db
from backend.router import ResponseData, router
from backend.validators import ValidationError

# Register all route modules
import backend.routes.admin_routes  # noqa: F401
import backend.routes.attendance_routes  # noqa: F401
import backend.routes.auth_routes  # noqa: F401
import backend.routes.class_routes  # noqa: F401
import backend.routes.dashboard_routes  # noqa: F401
import backend.routes.exam_routes  # noqa: F401
import backend.routes.fee_routes  # noqa: F401
import backend.routes.notice_routes  # noqa: F401
import backend.routes.portal_routes  # noqa: F401
import backend.routes.report_routes  # noqa: F401
import backend.routes.student_routes  # noqa: F401
import backend.routes.teacher_routes  # noqa: F401
import backend.routes.timetable_routes  # noqa: F401

MAX_BODY_BYTES = 5 * 1024 * 1024


class SchoolHTTPHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving REST API endpoints and static frontend assets."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise server logs
        pass

    def _send_json(self, status: int, payload: Dict[str, Any], headers: Dict[str, str] | None = None) -> None:
        raw = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(
        self,
        status: int,
        data: bytes,
        content_type: str,
        headers: Dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        length_hdr = self.headers.get("Content-Length")
        if not length_hdr:
            return {}
        try:
            length = int(length_hdr)
        except ValueError:
            raise ValidationError("Invalid Content-Length header.")
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValidationError("Request payload exceeds maximum allowed size (5 MB).")
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValidationError("Request body must be a JSON object.")
            return data
        except json.JSONDecodeError:
            raise ValidationError("Malformed JSON in request body.")

    def _handle_request(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path.startswith("/api/"):
            handler, params = router.resolve(method, path)
            if not handler:
                self._send_json(404, {"error": f"Endpoint not found: {method} {path}"})
                return

            cookies = parse_cookies(self.headers.get("Cookie"))
            token = cookies.get(SESSION_COOKIE_NAME)
            user = verify_session_token(token) if token else None
            query_raw = parse_qs(parsed.query, keep_blank_values=False)
            query = {k: v[0] for k, v in query_raw.items() if v}

            try:
                body = self._read_json_body() if method in ("POST", "PUT", "PATCH") else {}
                ctx = {"user": user, "params": params, "query": query, "body": body}
                result = handler(ctx)
                if isinstance(result, ResponseData):
                    if isinstance(result.body, (bytes, bytearray)):
                        self._send_bytes(result.status, bytes(result.body), result.content_type, result.headers)
                    else:
                        self._send_json(result.status, result.body, result.headers)
                else:
                    self._send_json(200, result)
            except AuthError as exc:
                self._send_json(exc.status_code, {"error": exc.message})
            except ValidationError as exc:
                self._send_json(400, {"error": exc.message, "field": exc.field})
            except sqlite3.IntegrityError as exc:
                msg = str(exc)
                if "UNIQUE" in msg:
                    self._send_json(409, {"error": "A record with this unique identifier already exists."})
                elif "FOREIGN KEY" in msg:
                    self._send_json(400, {"error": "Referenced record does not exist or is in use."})
                else:
                    self._send_json(400, {"error": "Database integrity error: " + msg})
            except Exception as exc:
                self._send_json(500, {"error": f"Internal server error: {exc}"})
            return

        if method != "GET":
            self._send_json(405, {"error": "Method not allowed."})
            return

        # Serve uploaded files safely
        if path.startswith("/uploads/"):
            rel = path[len("/uploads/") :]
            safe_name = os.path.basename(rel)
            if not safe_name or safe_name != rel:
                self._send_json(403, {"error": "Forbidden"})
                return
            fpath = os.path.join(UPLOAD_DIR, safe_name)
            if os.path.isfile(fpath):
                ctype, _ = mimetypes.guess_type(fpath)
                with open(fpath, "rb") as fh:
                    self._send_bytes(200, fh.read(), ctype or "application/octet-stream")
                return
            self._send_json(404, {"error": "File not found"})
            return

        # Serve static frontend files
        rel_path = "index.html" if path in ("", "/") else path.lstrip("/")
        candidate = os.path.abspath(os.path.join(FRONTEND_DIR, rel_path))
        frontend_root = os.path.abspath(FRONTEND_DIR)
        if not candidate.startswith(frontend_root):
            self._send_json(403, {"error": "Forbidden"})
            return

        if not os.path.isfile(candidate):
            candidate = os.path.join(FRONTEND_DIR, "index.html")

        ctype, _ = mimetypes.guess_type(candidate)
        if candidate.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        elif candidate.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif candidate.endswith(".html"):
            ctype = "text/html; charset=utf-8"

        with open(candidate, "rb") as fh:
            data = fh.read()
        self._send_bytes(200, data, ctype or "application/octet-stream", {"Cache-Control": "no-cache"})

    def do_GET(self) -> None:
        self._handle_request("GET")

    def do_POST(self) -> None:
        self._handle_request("POST")

    def do_PUT(self) -> None:
        self._handle_request("PUT")

    def do_DELETE(self) -> None:
        self._handle_request("DELETE")


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    """Initialize database and start the Brilliant Public School web server."""
    init_db()
    server = ThreadingHTTPServer((host, port), SchoolHTTPHandler)
    print("============================================================")
    print("  Brilliant Public School - School Management Software")
    print(f"  Running at: http://{host}:{port}")
    print("  Press Ctrl+C to stop the server.")
    print("============================================================")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server cleanly...")
    finally:
        server.server_close()
