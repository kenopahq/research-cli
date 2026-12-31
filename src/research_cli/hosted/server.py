"""Private HTTP backend. Terminate TLS at the private edge, never on a public port."""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import Caller, Callers, unique_object, validate_providers
from .dispatch import COMMANDS, validate
from .jobs import Busy, Jobs
from .worker import run_provider

_DEADLINE = 120
_MAX_BODY = 32 * 1024
_RESOURCE = re.compile(r"/v1/(jobs|files)/([0-9a-f]{32})(\?.*)?")


class Server(ThreadingHTTPServer):
    daemon_threads = False  # drain in-flight requests before tearing down the job store
    request_queue_size = 32

    def __init__(self, address, callers: Callers | None = None, *, tailnet: bool = False,
                 providers: dict[str, str] | None = None, runner=run_provider):
        if (callers is None) != tailnet:
            raise ValueError("choose a caller registry or explicit tailnet access")
        if providers is not None and not tailnet:
            raise ValueError("provider settings require explicit tailnet access")
        if providers is not None:
            providers = validate_providers(providers)
        # A login header is not a credential. Never accept one from a TCP peer,
        # not even localhost. The identity-aware ingress alone may share this mount.
        trusted_ingress = callers is not None and callers.trusted_ingress
        if trusted_ingress != isinstance(address, Path):
            raise ValueError("trusted ingress requires a private Unix socket")
        self._bound_socket = None
        if trusted_ingress:
            parent = address.parent.stat()
            if not address.is_absolute() or parent.st_uid != os.geteuid() or parent.st_mode & 0o077:
                raise ValueError("provide an absolute path in an owned 0700 directory")
            self.address_family = socket.AF_UNIX
            address = str(address)
        super().__init__(address, Handler)
        self.callers = callers
        self.tailnet = tailnet
        self.providers = providers if providers is not None else {}
        self.jobs = Jobs(runner, deadline=_DEADLINE, shared_limits=tailnet)
        self.slots = threading.BoundedSemaphore(self.request_queue_size)

    def server_bind(self):
        if self.address_family == socket.AF_INET:
            return super().server_bind()
        socketserver.TCPServer.server_bind(self)
        path = Path(self.server_address)
        self._bound_socket = (path, path.lstat())
        path.chmod(0o600)

    def process_request(self, request, client_address):
        # A long poll holds a connection, not a provider worker. Cap both separately.
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            request.settimeout(15)
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def server_close(self):
        super().server_close()
        if self._bound_socket:
            path, original = self._bound_socket
            self._bound_socket = None
            try:
                if os.path.samestat(original, path.lstat()):
                    path.unlink()
            except FileNotFoundError:
                pass
        if hasattr(self, "jobs"):
            self.jobs.close()

    def handle_error(self, request, client_address):
        # Do not log request data, upstream exception text or caller identities.
        pass


class Handler(BaseHTTPRequestHandler):
    server: Server
    server_version = "research-api"
    sys_version = ""

    def log_message(self, format, *args):
        pass  # The default access log includes the raw request target.

    def _send(self, status: int, data: bytes, kind: str) -> None:
        self.close_connection = True
        self.send_response(status)
        self.send_header("Connection", "close")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 401 and self.server.callers is not None and not self.server.callers.trusted_ingress:
            self.send_header("WWW-Authenticate", "Bearer")
        if status == 429:
            self.send_header("Retry-After", "5")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, status: int, obj: dict) -> None:
        data = json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8")

    def _error(self, status: int, code: str, message: str) -> None:
        self._json(status, {"error": {"code": code, "message": message}})

    def send_error(self, code, message=None, explain=None):
        # BaseHTTPRequestHandler otherwise returns HTML and reflects arbitrary input.
        if code == 501:
            self._error(405, "method_not_allowed", "Unsupported method.")
        else:
            self._error(code, "bad_request", "Invalid HTTP request.")

    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        if self.server.tailnet and "Authorization" in self.headers:
            self._error(401, "unauthorized", "Authorization is not accepted on this network.")
            return False
        return True

    def _caller(self) -> Caller | None:
        registry = self.server.callers
        if registry is None:
            # The network grants access. Only the scope owns results; no header identifies a person.
            scopes = self.headers.get_all("X-Research-Scope", [])
            if len(scopes) != 1 or not re.fullmatch(r"[0-9a-f]{64}", scopes[0]):
                self._error(401, "unauthorized", "One valid X-Research-Scope header is required.")
                return None
            owner = hashlib.sha256(scopes[0].encode("ascii")).hexdigest()
            return Caller(owner, "", self.server.providers)
        headers = self.headers.get_all("Authorization", [])
        logins = self.headers.get_all("Tailscale-User-Login", [])
        caller = None
        if len(headers) + len(logins) == 1:
            caller = registry.authenticate(self.headers.get("Authorization"),
                                           login=self.headers.get("Tailscale-User-Login"))
        if caller is None:
            self._error(401, "unauthorized", "Research API authentication required.")
        return caller

    def _missing(self) -> None:
        self._error(404, "not_found", "Resource not found or expired.")

    def do_GET(self) -> None:
        if self.path == "/healthz":
            return self._json(200, {"ok": True})
        if self.path == "/v1/capabilities":
            if not self.server.tailnet and self._caller() is None:
                return
            return self._json(200, {"api": "v1", "commands": COMMANDS, "deadline_seconds": _DEADLINE})
        caller = self._caller()
        if caller is None:
            return
        match = _RESOURCE.fullmatch(self.path)
        if not match:
            return self._missing()
        resource, key, query = match.groups()
        if resource == "files":
            if query:
                return self._missing()
            blob = self.server.jobs.file(caller.id, key)
            if blob is None:
                return self._missing()
            return self._send(200, blob, "application/octet-stream")
        if query and not re.fullmatch(r"\?wait=([0-9]|10)", query):
            return self._error(400, "bad_request", "wait must be 0 to 10 seconds.")
        wait = int(query.removeprefix("?wait=")) if query else 0
        outcome = self.server.jobs.get(caller.id, key, wait=wait)
        if outcome is None:
            return self._missing()
        self._json(200, outcome)

    def do_POST(self) -> None:
        caller = self._caller()
        if caller is None:
            return
        if self.path != "/v1/jobs":
            return self._missing()
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers
                or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0])):
            return self._error(400, "bad_request", "Supply one Content-Length and no encoding.")
        length = int(lengths[0])
        if length > _MAX_BODY:
            return self._error(413, "bad_request", "Request exceeds 32 KiB.")
        if len(self.headers.get_all("Content-Type", [])) != 1 or self.headers.get_content_type() != "application/json":
            return self._error(415, "bad_request", "Expected application/json.")
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError
            data = json.loads(body.decode("utf-8"), object_pairs_hook=unique_object)
            if not isinstance(data, dict) or set(data) != {"argv"}:
                raise ValueError
            argv = data["argv"]
            if not isinstance(argv, list) or not 2 <= len(argv) <= 96:
                raise ValueError
            if any(not isinstance(s, str) or not s.isprintable() or len(s) > 4096 for s in argv):
                raise ValueError
            if self.server.tailnet and any(self.headers["X-Research-Scope"] in arg for arg in argv):
                raise ValueError
            args = validate(argv)
            if argv[:2] != [args.provider, args.operation]:
                # The scheduler keys account serialization and cache policy off the prefix.
                raise ValueError
        except (ValueError, RecursionError):
            return self._error(400, "bad_request", "Invalid or unsupported research command.")
        try:
            enrich = bool(getattr(args, "download", None) or getattr(args, "media", None))
            settings = caller.keys_for(args.provider, args.operation, enrich=enrich)
            job = self.server.jobs.submit(caller.id, argv, settings)
        except Busy:
            return self._error(429, "busy", "Research capacity or caller limit reached. Try again later.")
        self._json(202, job)
