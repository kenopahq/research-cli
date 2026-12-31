"""Exercise the two-file skill outside the checkout. No provider or API credentials."""

from __future__ import annotations

import json
import os
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "research-api"
sys.path.insert(0, str(ROOT / "tests"))
from fixtures import FixtureHandler  # noqa: E402

TOKEN = "synthetic-client-marker-" + "0" * 32
JOB = "1a" * 16
FILE = "2b" * 16
WAIT = f"/v1/jobs/{JOB}?wait=10"
REF = {"file_id": FILE, "name": "notes.txt", "size": 3}
CAPS = {"api": "v1", "commands": {"brave": ["search"]}, "deadline_seconds": 120}
RESULT = {"provider": "brave", "results": [{"title": "A fixture"}]}
STALL = object()


def succeeded(result=RESULT, partial=False):
    return {"id": JOB, "status": "succeeded", "partial": partial, "result": result}


def search_result(*refs):
    return {"results": [{"telegram": {"download": {"path": ref}}} for ref in refs]}


class HostedHandler(FixtureHandler):
    def do_GET(self):
        self.server.calls.append((self.command, self.path, self.headers, self._read_body()))
        status, body = self.server.routes.get(self.path, (404, {}))
        if body is STALL:
            # Never send a header. Wait for the bounded client to close the socket.
            self.connection.settimeout(4)
            self.connection.recv(1)
            return
        if callable(body):
            body = body()
        if status == 307:
            self.send_response(status)
            self.send_header("Location", self.server.origin + "/must-not-follow")
            self.end_headers()
        elif isinstance(body, bytes):
            self._send_bytes(status, body, "application/octet-stream")
        else:
            self._send(status, body)

    do_POST = do_GET


class HostedClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), HostedHandler)
        cls.server.origin = f"http://127.0.0.1:{cls.server.server_port}"
        worker = threading.Thread(target=cls.server.serve_forever)
        worker.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(worker.join)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.skill = self.root / "skill"
        self.skill.mkdir()
        self.cwd = self.root / "project"
        self.cwd.mkdir()
        for name in ("SKILL.md", "research_cli.py"):
            shutil.copy2(SKILL / name, self.skill)
        self.script = self.skill / "research_cli.py"
        self.server.calls = []
        self.server.routes = {
            "/v1/capabilities": (200, CAPS),
            "/v1/jobs": (202, {"id": JOB, "status": "queued"}),
            WAIT: (200, succeeded()),
            f"/v1/files/{FILE}": (200, b"abc"),
        }
        self.env = {
            "PATH": os.environ["PATH"], "HOME": str(self.root), "TMPDIR": str(self.root),
            "XDG_CACHE_HOME": str(self.root), "PYTHONDONTWRITEBYTECODE": "1",
            "RESEARCH_API_TOKEN": TOKEN, "RESEARCH_API_URL": self.server.origin,
            "http_proxy": "http://127.0.0.1:0", "https_proxy": "http://127.0.0.1:0",
            "no_proxy": "",  # A proxy-aware HTTP client would fail even on loopback.
            "BRAVE_API_KEY": "unused-provider-marker",
        }

    def invoke(self, *args, code=0, prefix=None):
        command = prefix or [sys.executable, "-I", "-S", str(self.script)]
        proc = subprocess.run([*command, *args], env=self.env, cwd=self.cwd, capture_output=True,
                              text=True, timeout=8)
        self.assertNotIn(TOKEN, proc.stdout + proc.stderr)
        self.assertNotIn("unused-provider-marker", proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode, code, proc.stderr)
        if code:
            self.assertEqual(proc.stdout, "")
            self.assertTrue(proc.stderr)
        else:
            json.loads(proc.stdout)
        return proc

    def test_standalone_install_and_local_help(self):
        self.assertTrue(os.access(self.script, os.X_OK))
        self.assertEqual({p.name for p in SKILL.iterdir() if p.is_file()}, {"SKILL.md", "research_cli.py"})
        skill = (self.skill / "SKILL.md").read_text()
        self.assertIn("\nname: research-cli\n", skill)
        self.assertIn("research_cli.py", skill)
        self.env.pop("RESEARCH_API_TOKEN")
        self.env.pop("RESEARCH_API_URL")
        for args in [("--help",), ("--version",), ("help",), ("brave", "search", "-h")]:
            self.invoke(*args)
        self.assertIn("research_cli.py", self.invoke("help", "install").stdout)
        for key in ("RESEARCH_API_URL", "RESEARCH_API_TOKEN"):
            self.assertIn(key, self.invoke("help", "keys").stdout)
        binary = shutil.copy2(self.script, self.root / "research-cli")
        self.invoke("--version", prefix=[binary])
        self.env["RESEARCH_API_AUTH"] = "bearer"
        self.invoke("brave", "search", "q", code=2)
        self.assertFalse(self.server.calls)

    def test_default_h1_origin_and_tailscale_auth(self):
        with patch.dict(os.environ, {}, clear=True):
            client = runpy.run_path(str(self.script))
            api = client["API"]()
            self.assertEqual(api.url.geturl(), "https://research.h1.niyz.com")
            self.assertIsNone(api.token)
            self.assertEqual(len(api.scope), 64)

    def test_keep_local_and_disallowed_operations_off_http(self):
        report = self.invoke("feedback", "preview", "--title", TOKEN, code=2)
        self.assertIn("not available", report.stderr.lower())
        self.assertIn("feedback", report.stderr.lower())
        for args in [("telegram", "login", "--phone", TOKEN), ("--self-update",), ("login",),
                     ("telegram", "history", "name"), ("firecrawl", "map", "q"),
                     ("firecrawl", "papers", "login"), ("other", "search", "q"),
                     ("capabilities", "extra"), ("--base-url", "other", "feedback", "preview")]:
            self.invoke(*args, code=2)
        self.assertFalse(self.server.calls)

    def test_do_not_transmit_credentials_ambiguous_flags_or_paths(self):
        for flag in ("--api-id", "--phone", "--code", "--api-hash", "--session", "--password",
                     "--api-key", "--auth-token", "--cookie", "--base-url", "--base", "--login",
                     "--proxy", "--self-update", "--output", "-o", "--down", "--download-dir"):
            with self.subTest(flag=flag):
                self.invoke("brave", "search", "q", f"{flag}=value", code=2)
        for rest in [("--out", "local"), ("--o=local",), ("--download", "local"), ("-o",),
                     ("-o=",), ("--output=",), ("--output", "--chat", "local"),
                     ("-oone", "--output", "two"), ("--", "-olocal"), ("-o", "a", "b"),
                     ("--chat=/tmp/local",), ("--output", "@files"), ("--output", " "),
                     ("--output-format=local",), ("--chat=relative/local",)]:
            self.invoke("telegram", "download", "1", *rest, code=2)
        for value in ("/private/file", "../local", "~/local", "./here", "file:///private",
                      r"C:\folder\file", "https://user:pass@example.org/", "HTTPS://user@example.org/",
                      "https://example.org/?api_key=local", " /tmp/file", "private/local", TOKEN):
            self.invoke("exa", "contents", value, code=2)
        for args in [("--dow=private",), ("--download", "one", "--download=two"), ("--download=",),
                     ("--private",), ("--allow-large",)]:
            self.invoke("telegram", "search", "q", *args, code=2)
        self.assertFalse(self.server.calls)

    def test_require_exact_origin_and_token(self):
        origin = self.server.origin
        for url in ("http://example.org", "http://localhost", "http://127.1", "ftp://127.0.0.1",
                    origin + "/api", origin + "?", origin + "#", origin + "/?key=hidden",
                    origin.replace("//", "//user:pass@"), origin + "\n", "https://[::1]extra",
                    "https://example.org:0", "https://example.org:90000", "https://bad\\host",
                    "https://.", "https://bad..host", "https://-invalid"):
            self.env["RESEARCH_API_URL"] = url
            self.invoke("capabilities", code=2)
        self.env["RESEARCH_API_URL"] = origin
        for token in ("", " ", "x" * 31, "y" * 257, TOKEN + "+", TOKEN + "\r\nInjected: yes"):
            self.env["RESEARCH_API_TOKEN"] = token
            self.invoke("capabilities", code=2)
        self.assertFalse(self.server.calls)

    def test_auth_modes_fail_closed_before_network(self):
        for mode in ("", "unknown", "Tailscale", "bearre"):
            self.env["RESEARCH_API_AUTH"] = mode
            self.invoke("capabilities", code=2)
        self.env["RESEARCH_API_AUTH"] = "tailscale"
        self.env["RESEARCH_API_URL"] = self.server.origin.replace("http:", "https:")
        self.invoke("capabilities", code=2)  # mixed bearer and identity-aware access
        self.env.pop("RESEARCH_API_TOKEN")
        self.env["RESEARCH_API_URL"] = self.server.origin
        self.invoke("capabilities", code=2)  # no cleartext exception for this mode
        self.env["RESEARCH_API_AUTH"] = "bearer"
        self.invoke("capabilities", code=2)
        self.assertFalse(self.server.calls)

    def test_tailscale_https_scopes_each_invocation_without_identity_headers(self):
        self.env["RESEARCH_API_AUTH"] = "tailscale"
        self.env["RESEARCH_API_URL"] = self.server.origin.replace("http:", "https:")
        self.env.pop("RESEARCH_API_TOKEN")
        self.env["TAILSCALE_USER_LOGIN"] = "not-an-identity-source"
        self.env["RESEARCH_API_SCOPE"] = "e" * 64
        self.server.routes[WAIT] = (200, succeeded({"path": REF}))
        # Substitute the TLS socket layer only. All headers reach the loopback fixture.
        launch = """
import http.client, runpy, sys
http.client.HTTPSConnection = http.client.HTTPConnection
http.client.HTTPConnection = None
runpy.run_path(sys.argv.pop(1), run_name='__main__')
"""
        prefix = [sys.executable, "-I", "-S", "-c", launch, self.script]
        self.invoke("capabilities", prefix=prefix)
        self.assertNotIn("X-Research-Scope", self.server.calls[0][2])
        scopes = set()
        for output in ("first", "second"):
            proc = self.invoke("telegram", "export", "q", "-o", output, prefix=prefix)
            calls = self.server.calls[-3:]
            self.assertEqual([path for _, path, _, _ in calls], ["/v1/jobs", WAIT, f"/v1/files/{FILE}"])
            scope = calls[0][2].get("X-Research-Scope", "")
            self.assertRegex(scope, r"^[0-9a-f]{64}$")
            self.assertNotIn(scope, scopes | {self.env["RESEARCH_API_SCOPE"]})
            scopes.add(scope)
            self.assertNotIn(scope, proc.stdout + proc.stderr)
            for _, _, headers, body in calls:
                self.assertEqual(headers.get_all("X-Research-Scope"), [scope])
                self.assertNotIn(scope, str(body))
        self.assertEqual(len(self.server.calls), 7)
        for _, _, headers, body in self.server.calls:
            self.assertLessEqual(set(k.lower() for k in headers),
                                 {"host", "accept-encoding", "content-type", "content-length", "x-research-scope"})
            self.assertNotIn("not-an-identity-source", str(headers) + str(body))
        self.server.routes[WAIT] = (200, lambda: succeeded({"text": self.server.calls[-1][2]["X-Research-Scope"]}))
        proc = self.invoke("brave", "search", "q", code=1, prefix=prefix)
        self.assertNotIn(self.server.calls[-1][2]["X-Research-Scope"], proc.stderr)

    def test_send_only_native_argv_and_poll_one_job(self):
        answers = iter([{"id": JOB, "status": "running"}, succeeded(partial=True)])
        self.server.routes[WAIT] = (200, lambda: next(answers))
        args = ["brave", "search", "feedback café", "--country=us", "--count", "4"]
        proc = self.invoke(*args)
        self.assertIn("partial", proc.stderr.lower())
        self.assertEqual(json.loads(proc.stdout), RESULT)
        self.assertEqual([(m, p) for m, p, _, _ in self.server.calls],
                         [("POST", "/v1/jobs"), ("GET", WAIT), ("GET", WAIT)])
        for _, _, headers, body in self.server.calls:
            self.assertEqual(headers.get_all("Authorization"), ["Bearer " + TOKEN])
            self.assertNotIn("X-Research-Scope", headers)
            self.assertNotIn("unused-provider-marker", str(headers) + str(body))
        self.assertEqual(self.server.calls[0][2]["Content-Type"], "application/json")
        self.assertEqual(json.loads(self.server.calls[0][3]), {"argv": args})

    def test_isolated_import_and_stalled_transfer_wall_bound(self):
        self.server.routes[WAIT] = (200, succeeded({"path": REF}))
        self.server.routes[f"/v1/files/{FILE}"] = (200, STALL)
        launch = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location('client', sys.argv.pop(1))
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)
assert not {'research_cli', 'telethon', 'site'} & sys.modules.keys()
assert client.WALL_SECONDS > 120
client.WALL_SECONDS = 0.5
raise SystemExit(client.main())
"""
        proc = self.invoke("telegram", "export", "q", code=1,
                           prefix=[sys.executable, "-I", "-S", "-c", launch, self.script])
        self.assertIn("timed out", proc.stderr)
        self.assertEqual(self.server.calls[-1][1], f"/v1/files/{FILE}")
        self.assertFalse(list(self.cwd.iterdir()))

    def test_passthrough_opaque_cursor_and_public_targets(self):
        for args in (["x", "thread", "12345", "--cursor", "next/abc+def=="],
                     ["telegram", "get", "t.me/example/123"],
                     ["firecrawl", "papers", "inspect", "doi:10.1000/123"],
                     ["bgpt", "search", "wind", "--output-format=evidence"]):
            self.invoke(*args)
            self.assertEqual(json.loads(self.server.calls[-2][3])["argv"], args)

    def test_skill_examples_and_exact_operation_set(self):
        expected = set("""bgpt:search brave:search brave:llm-context exa:search exa:contents
            firecrawl:search firecrawl:scrape firecrawl:papers reddit:search reddit:thread
            reddit:subreddit x:search x:thread telegram:search telegram:sources telegram:mentions
            telegram:export telegram:catalogs telegram:get telegram:download""".split())
        seen = set()
        for line in (self.skill / "SKILL.md").read_text().splitlines():
            if not line.startswith("research-cli "):
                continue
            args = shlex.split(line)[1:]
            if args[0] in ("capabilities", "help", "--version", "--help"):
                continue
            key = ":".join(args[:2])
            seen.add(key)
            if key in ("telegram:download", "telegram:export"):
                self.server.routes[WAIT] = (200, succeeded({"path": {**REF, "name": key.split(":")[1]}}))
            else:
                self.server.routes[WAIT] = (200, succeeded({"results": []}))
            with self.subTest(command=line):
                self.invoke(*args)
        self.assertEqual(seen, expected)

    def test_explicit_capabilities_and_incompatible_replies(self):
        self.assertEqual(json.loads(self.invoke("capabilities").stdout), CAPS)
        self.assertEqual(self.server.calls[0][:2], ("GET", "/v1/capabilities"))
        future = {**CAPS, "commands": {"brave": ["search", "future"]}, "deadline_seconds": 45}
        self.server.routes["/v1/capabilities"] = (200, future)
        self.assertEqual(json.loads(self.invoke("capabilities").stdout), future)
        self.invoke("brave", "future", "q", code=2)
        self.assertEqual(len(self.server.calls), 2)
        for extra in ({"api": "v2"}, {"commands": []}, {"commands": {"x": "thread"}},
                      {"commands": {"x": [None]}}, {"deadline_seconds": 0},
                      {"deadline_seconds": 151}, {"deadline_seconds": True}):
            self.server.routes["/v1/capabilities"] = (200, {**CAPS, **extra})
            self.invoke("capabilities", code=1)

    def test_reject_incompatible_job_replies_and_secrets(self):
        for job in ([], {"status": "queued"}, {"id": "../other", "status": "queued"},
                    {"id": JOB.upper(), "status": "queued"}, {"id": JOB, "status": "done"},
                    {"id": JOB, "status": "failed"}, {**succeeded(), "id": FILE},
                    {**succeeded(), "api": "v2"}, succeeded([]), succeeded(partial="false"),
                    succeeded({"text": TOKEN}), succeeded({"text": float("nan")}),
                    {"id": JOB, "status": "succeeded", "result": {}}, b"not JSON"):
            self.server.routes[WAIT] = (200, job)
            self.invoke("x", "search", "q", code=1)
        for reply in ((200, succeeded()), (202, {"id": "../job", "status": "queued"}),
                      (202, succeeded({"body": "x" * (8 * 1024 * 1024)}))):
            self.server.routes["/v1/jobs"] = reply
            self.invoke("x", "search", "q", code=1)

    def test_errors_and_redirects_do_not_leak_secrets(self):
        for label, status, code in [("auth", 401, 2), ("bad_request", 400, 2), ("busy", 429, 1), ("timed_out", 0, 1),
                                    ("missing_key", 0, 2), ("usage", 0, 2), ("provider_error", 0, 1)]:
            error = {"code": label, "message": "tgstat " + TOKEN + " unused-provider-marker"}
            if status:
                self.server.routes["/v1/jobs"] = (status, {"error": error})
            else:
                self.server.routes["/v1/jobs"] = (202, {"id": JOB, "status": "failed", "error": error})
            proc = self.invoke("telegram", "search", "q", code=code)
            if label in ("busy", "timed_out"):
                self.assertIn(label.replace("_", " "), proc.stderr.lower())
        self.server.routes["/v1/jobs"] = (307, None)
        self.invoke("bgpt", "search", "q", code=1)
        self.assertTrue(all(call[1] == "/v1/jobs" for call in self.server.calls))

    def test_strip_all_local_output_forms_and_materialize(self):
        self.server.routes[WAIT] = (200, succeeded({"path": REF, "metadata": REF}))
        for i, flags in enumerate((("--output", "local0"), ("--output=local1",), ("-o", "local2"),
                                   ("-olocal3",), ("-o=local4",), ())):
            op = "export" if i % 2 else "download"
            proc = self.invoke("telegram", op, "123", *flags)
            output = self.cwd / (f"local{i}" if flags else REF["name"])
            self.assertEqual(json.loads(proc.stdout), {"path": str(output), "metadata": REF})
            self.assertEqual(output.read_bytes(), b"abc")
            self.assertEqual(json.loads(self.server.calls[-3][3]), {"argv": ["telegram", op, "123"]})
            self.assertEqual(self.server.calls[-1][:2], ("GET", f"/v1/files/{FILE}"))
            self.assertEqual(self.server.calls[-1][2]["Authorization"], "Bearer " + TOKEN)

    def test_search_rewrites_only_requested_download_paths(self):
        payload = search_result(REF)
        self.server.routes[WAIT] = (200, succeeded(payload, partial=True))
        for op in ("brave", "telegram"):
            self.invoke(op, "search", "q")
        self.assertFalse(any("/files/" in p for _, p, _, _ in self.server.calls))
        for i, opts in enumerate((("--download=out0",), ("--download", "out1"))):
            proc = self.invoke("telegram", "search", "q", *opts, "--media", "document")
            output = self.cwd / f"out{i}" / REF["name"]
            self.assertEqual(json.loads(proc.stdout), search_result(str(output)))
            self.assertEqual(output.read_bytes(), b"abc")
            self.assertEqual(json.loads(self.server.calls[-3][3])["argv"],
                             ["telegram", "search", "q", "--download", "@files", "--media", "document"])

    def test_refuse_unsafe_references_before_fetch(self):
        for bad in [{"name": name} for name in ["", ".", "..", "../bad", ".profile", "a/b", r"a\b",
                                               "A:bad", "a\x00b", "a\nb", "x ", "NUL.txt"]] + [
            {"file_id": FILE.upper()}, {"file_id": "../bad"}, {"size": True}, {"size": -1},
            {"size": "3"}, {"size": 25 * 1024 * 1024 + 1}, {"url": "https://example.org"},
        ]:
            self.server.routes[WAIT] = (200, succeeded({"path": {**REF, **bad}}))
            self.invoke("telegram", "download", "123", "-olocal", code=1)
        other = {**REF, "file_id": "f" * 32, "name": "other", "size": 25 * 1024 * 1024}
        self.server.routes[WAIT] = (200, succeeded(search_result(REF, other)))
        self.invoke("telegram", "search", "q", "--download", ".", code=1)
        self.assertFalse(any("/files/" in p for _, p, _, _ in self.server.calls))
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_no_partial_files_even_if_second_download_fails(self):
        other = {**REF, "file_id": "f" * 32, "name": "other"}
        self.server.routes[WAIT] = (200, succeeded(search_result(REF, other)))
        for reply in ((200, b"ab"), (200, b"abcd"), (307, None), (404, {"error": {"code": "gone", "message": TOKEN}})):
            self.server.routes[f"/v1/files/{other['file_id']}"] = reply
            self.invoke("telegram", "search", "q", "--download", ".", code=1)
            self.assertEqual(list(self.cwd.iterdir()), [])
        self.assertNotIn("/must-not-follow", [p for _, p, _, _ in self.server.calls])
        self.server.routes[f"/v1/files/{other['file_id']}"] = (200, b"xyz")
        keep = self.cwd / "other"
        keep.write_bytes(b"keep")
        self.invoke("telegram", "search", "q", "--download", ".", code=1)
        self.assertEqual(list(self.cwd.iterdir()), [keep])
        self.assertEqual(keep.read_bytes(), b"keep")

    def test_no_clobber_or_symlinks(self):
        self.server.routes[WAIT] = (200, succeeded({"path": REF}))
        keep = self.cwd / REF["name"]
        keep.write_bytes(b"keep")
        (self.cwd / "link").symlink_to(self.skill, target_is_directory=True)
        (self.cwd / "dangling").symlink_to(self.skill / "missing")
        for output in (".", REF["name"], "link", "link/new/file", "dangling"):
            self.invoke("telegram", "export", "q", "--output", output, code=1)
        self.assertEqual(keep.read_bytes(), b"keep")
        self.assertEqual(sorted(p.name for p in self.skill.iterdir()), ["SKILL.md", "research_cli.py"])
