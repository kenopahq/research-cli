"""The private boundary: callers, worker isolation, and the actual HTTP service."""

import hashlib
import http.client
import io
import json
import os
import secrets
import socket
import tempfile
import threading
import unittest
from contextlib import contextmanager, redirect_stderr
from functools import partial
from pathlib import Path
from unittest.mock import patch

from research_cli.hosted.config import load_callers, load_providers
from research_cli.hosted.jobs import Jobs
from research_cli.hosted.worker import provider_transport, run_provider
from research_cli.http import HttpRequest
from research_cli.providers import brave, x


def account(name, token, **keys):
    return {"id": name, "token_sha256": hashlib.sha256(token.encode()).hexdigest(), "providers": keys}


def callers_for(*entries, trusted_ingress=False):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "callers.json"
        path.write_text(json.dumps({"callers": entries}), encoding="utf-8")
        return load_callers(path, trusted_ingress=trusted_ingress)


def providers_for(content):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "providers.json"
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return load_providers(path)


class ConfigTests(unittest.TestCase):
    def test_tailnet_requires_explicit_exclusive_startup(self):
        from research_cli.hosted import __main__ as service
        from research_cli.hosted.server import Server

        with (
            patch.object(service, "Server") as server, patch.object(service, "load_callers") as load,
            patch.object(service.signal, "signal"), redirect_stderr(io.StringIO()),
        ):
            for args in ([], ["--tail"], ["--tailnet", "--config", "registry"],
                         ["--tailnet", "--tailscale-socket", "/edge.sock"]):
                with patch("sys.argv", ["hosted", *args]), self.assertRaises(SystemExit) as exc:
                    service.main()
                self.assertEqual(exc.exception.code, 2)
            server.assert_not_called()
            with patch("sys.argv", ["hosted", "--bind", "0.0.0.0", "--port", "8080", "--tailnet"]):
                service.main()
            server.assert_called_once_with(("0.0.0.0", 8080), None, tailnet=True)
            load.assert_not_called()

        address = ("127.0.0.1", 0)
        with self.assertRaises(ValueError):
            Server(address, None)
        with self.assertRaises(ValueError):
            Server(address, callers_for(account("one", secrets.token_urlsafe(32))), tailnet=True)
        with self.assertRaises(ValueError):
            Server(Path("/edge.sock"), None, tailnet=True)

    def test_scoped_tokens_and_keys(self):
        alice, bob = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        auth = callers_for(account("alice", alice, BRAVE_API_KEY="first", EXA_API_KEY="other"),
                           account("bob", bob, BRAVE_API_KEY="second"))
        for token in (None, "Basic " + alice, "Bearer invalid", "Bearer " + alice + " ", "Bearer é"):
            self.assertIsNone(auth.authenticate(token))
        caller = auth.authenticate("Bearer " + alice)
        self.assertEqual(caller.id, "alice")
        self.assertEqual(caller.keys_for("brave", "search"), {"BRAVE_API_KEY": "first"})
        self.assertEqual(auth.authenticate("Bearer " + bob).keys_for("exa", "search"), {})
        self.assertNotIn("first", repr(caller))

    def test_refuses_ambiguous_identity_and_unsafe_configuration(self):
        first = account("one", secrets.token_urlsafe(32), TELEGRAM_SESSION="synthetic-account")
        second = account("two", secrets.token_urlsafe(32))
        for invalid in ([], [first, dict(first, id="two")], [first, dict(second, id="one")],
                        [first, dict(second, providers=first["providers"])], [dict(second, id="../")],
                        [dict(first, token_sha256="not-a-digest")], [dict(first, token="plaintext")],
                        [dict(first, providers={"RESEARCH_CLI_BASE_URL": "ignored"})],
                        [dict(first, providers={"TELEGRAM_SESSION_FILE": "forbidden"})],
                        [dict(first, providers={"EXA_API_KEY": "line\nbreak"})]):
            with self.assertRaises(ValueError) as err:
                callers_for(*invalid)
            self.assertNotIn("synthetic-account", str(err.exception))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('{"callers":null,"callers":[' + json.dumps(second) + ']}')
            with self.assertRaises(ValueError):
                load_callers(path)

    def test_ingress_principals_are_not_bearer_credentials(self):
        entries = [{"id": user, "login": user + "@example.org", "providers": {}}
                   for user in ("alice", "bob")]
        with self.assertRaises(ValueError):
            callers_for(*entries)
        with self.assertRaises(ValueError):
            callers_for(*entries, account("pat", secrets.token_urlsafe(32)), trusted_ingress=True)
        auth = callers_for(*entries, trusted_ingress=True)
        self.assertIsNone(auth.authenticate(None))
        self.assertIsNone(auth.authenticate(None, login="unknown@example.org"))
        self.assertIsNone(auth.authenticate("Bearer mixed", login="bob@example.org"))
        self.assertEqual(auth.authenticate(None, login="bob@example.org").id, "bob")

    def test_providers_flag_requires_tailnet_and_fails_closed(self):
        from research_cli.hosted import __main__ as service

        settings = {"BRAVE_API_KEY": "synthetic-brave-key"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "providers.json"
            path.write_text(json.dumps({"providers": settings}), encoding="utf-8")
            with (
                patch.object(service, "Server") as server, patch.object(service, "load_callers"),
                patch.object(service, "load_providers", return_value=settings) as load,
                patch.object(service.signal, "signal"), redirect_stderr(io.StringIO()),
            ):
                for args in (["--providers", str(path)],
                             ["--config", "registry", "--providers", str(path)]):
                    with patch("sys.argv", ["hosted", *args]), self.assertRaises(SystemExit) as exc:
                        service.main()
                    self.assertEqual(exc.exception.code, 2)
                server.assert_not_called()
                load.assert_not_called()
                with patch("sys.argv", ["hosted", "--tailnet", "--providers", str(path)]):
                    service.main()
                server.assert_called_once_with(("127.0.0.1", 8080), None, tailnet=True, providers=settings)
                load.assert_called_once_with(path)

            bad = Path(tmp) / "bad.json"
            bad.write_text('{"providers":{"BRAVE_API_KEY":"synthetic-secret-value\\n"}}', encoding="utf-8")
            for candidate in (bad, Path(tmp) / "missing.json"):
                with (
                    patch.object(service, "Server") as server, patch.object(service.signal, "signal"),
                    redirect_stderr(io.StringIO()) as err,
                ):
                    with patch("sys.argv", ["hosted", "--tailnet", "--providers", str(candidate)]), \
                            self.assertRaises(SystemExit) as exc:
                        service.main()
                    self.assertEqual(exc.exception.code, 2)
                    server.assert_not_called()
                    self.assertNotIn("synthetic", err.getvalue())


class ProviderConfigTests(unittest.TestCase):
    def test_loads_one_nonempty_provider_mapping(self):
        settings = {"BRAVE_API_KEY": "synthetic-brave-key", "TGSTAT_SIRK": "synthetic-session"}
        self.assertEqual(providers_for(json.dumps({"providers": settings})), settings)

    def test_rejects_invalid_provider_documents_without_echoing_values(self):
        good = {"BRAVE_API_KEY": "synthetic-brave-key"}
        for document in (
            [], {}, {"providers": {}}, {"providers": good, "callers": []},
            {"providers": {"RESEARCH_CLI_BASE_URL": "synthetic-value"}},
            {"providers": {"TELEGRAM_SESSION_FILE": "synthetic-value"}},
            {"providers": {"BRAVE_API_KEY": ""}},
            {"providers": {"BRAVE_API_KEY": " synthetic-brave-key"}},
            {"providers": {"BRAVE_API_KEY": "synthetic-brave-key\n"}},
            {"providers": {"BRAVE_API_KEY": "line\nbreak"}},
            {"providers": {"BRAVE_API_KEY": 7}},
            {"providers": ["synthetic-brave-key"]},
        ):
            with self.subTest(document=document):
                with self.assertRaises(ValueError) as err:
                    providers_for(json.dumps(document))
                self.assertNotIn("synthetic", str(err.exception))

    def test_rejects_duplicate_keys_and_oversized_files(self):
        for text in (
            '{"providers":{"BRAVE_API_KEY":"synthetic-one","BRAVE_API_KEY":"synthetic-two"}}',
            '{"providers":{"BRAVE_API_KEY":"synthetic-one"},"providers":{"BRAVE_API_KEY":"synthetic-two"}}',
        ):
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as err:
                    providers_for(text)
                self.assertNotIn("synthetic", str(err.exception))
        with self.assertRaises(ValueError):
            providers_for(b'{"providers":{"BRAVE_API_KEY":"' + b"a" * (1024 * 1024) + b'"}}')
        with self.assertRaises(ValueError):
            providers_for(b"\xff")

    def test_server_requires_tailnet_and_a_valid_provider_mapping(self):
        from research_cli.hosted.server import Server

        address = ("127.0.0.1", 0)
        settings = {"BRAVE_API_KEY": "synthetic-brave-key"}
        with self.assertRaises(ValueError):
            Server(address, callers_for(account("one", secrets.token_urlsafe(32))), providers=settings)
        with self.assertRaises(ValueError):
            Server(address, None, tailnet=True, providers={})
        for invalid in ({"UNKNOWN_KEY": "synthetic"}, {"BRAVE_API_KEY": ""},
                        {"BRAVE_API_KEY": " synthetic"}, {"BRAVE_API_KEY": 3}):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError) as err:
                    Server(address, None, tailnet=True, providers=invalid)
                self.assertNotIn("synthetic", str(err.exception))
        with Server(address, None, tailnet=True, providers=settings) as server:
            self.assertEqual(server.providers, settings)


class WorkerTests(unittest.TestCase):
    def test_no_cross_provider_destinations_or_redirects(self):
        transport = provider_transport("brave", 1)
        for url in ("http://127.0.0.1/", "https://example.org/", "https://api.exa.ai/",
                    brave.DEFAULT_ORIGIN + "@example.org/"):
            with self.assertRaises(ValueError):
                transport(HttpRequest("GET", url))
        req = brave.build_search_request("test", api_key="fixture")
        with patch("urllib.request.HTTPSHandler.https_open") as opening:
            opening.return_value.code = 302
            opening.return_value.msg = "Moved"
            opening.return_value.info.return_value = {"location": "https://example.org"}
            with self.assertRaises(ValueError):
                transport(req)
            self.assertEqual(opening.call_count, 1)

    def test_no_cookies_on_an_asset_cdn(self):
        req = x.build_asset_request(x.ASSET_ORIGIN + "/asset", auth_token="synthetic", ct0="fake")
        with patch("urllib.request.OpenerDirector.open") as opening:
            response = opening.return_value
            response.status, response.headers, response.read.return_value = 200, {}, b"ok"
            self.assertEqual(provider_transport("x", 1)(req).body, b"ok")
            self.assertFalse(opening.call_args.args[0].has_header("Cookie"))

    def test_deadline_kills_a_worker_and_host_environment_is_not_inherited(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"BRAVE_API_KEY": "not-inherited"}):
            directory = Path(tmp)
            job = run_provider(["brave", "search", "example"], {}, directory, 0.0001)
            self.assertEqual(job["error"]["code"], "timed_out")
            job = run_provider(["brave", "search", "example"], {}, directory, 10)
            self.assertEqual(job["error"]["code"], "missing_key")
            self.assertNotIn("not-inherited", str(job))
            self.assertEqual(list(directory.iterdir()), [])


@contextmanager
def serve(callers, **kwargs):
    from research_cli.hosted.server import Server

    with Server(("127.0.0.1", 0), callers, **kwargs) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join(5)


def request(address, route, token=None, *, body=None, headers=None, method=None):
    connection = http.client.HTTPConnection(*address, timeout=15)
    try:
        fields = {"Content-Type": "application/json", **(headers or {})}
        if token:
            fields["Authorization"] = "Bearer " + token
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode()
        connection.request(method or ("POST" if body is not None else "GET"), route, body, fields)
        response = connection.getresponse()
        assert response.getheader("Cache-Control") == "no-store"
        data = response.read()
        if response.getheader("Content-Type").startswith("application/json"):
            data = json.loads(data)
        return response.status, data
    finally:
        connection.close()


class TailnetTests(unittest.TestCase):
    def test_public_reads_and_strict_stateful_scope(self):
        scope = "a" * 64
        valid = {"X-Research-Scope": scope}
        login = {"Tailscale-User-Login": "fixture@example.org"}
        with serve(None, tailnet=True) as address:
            for path in ("/healthz", "/v1/capabilities"):
                self.assertEqual(request(address, path)[0], 200)
                self.assertEqual(request(address, path, headers=login)[0], 200)
                self.assertEqual(request(address, path, headers={"Authorization": ""})[0], 401)
            malformed = ("", "a" * 63, "a" * 65, "A" * 64, "g" * 64, scope + "," + scope)
            invalid = [{}, login, {**valid, "Authorization": "Bearer invalid"}, {**valid, "x-research-scope": scope}]
            invalid.extend({"X-Research-Scope": value} for value in malformed)
            for headers in invalid:
                for path, body in (("/v1/jobs", b"bad"), ("/v1/jobs/" + "0" * 32, None),
                                   ("/v1/files/" + "0" * 32, None)):
                    with self.subTest(path=path, headers=headers):
                        status, error = request(address, path, body=body, headers=headers)
                        self.assertEqual((status, error["error"]["code"]), (401, "unauthorized"))
                        self.assertNotIn(scope, str(error))

    def test_scope_owns_jobs_and_files_but_never_reaches_the_runner_or_logs(self):
        seen = []
        file_id = "f" * 32

        def capture(argv, settings, directory, seconds):
            seen.append((argv, settings))
            (directory / "item").write_bytes(b"abc")
            return {"result": {"file_id": file_id}, "files": {file_id: "item"}, "partial": False}

        scope = secrets.token_hex(32)
        headers = {"X-Research-Scope": scope, "Tailscale-User-Login": "fixture@example.org"}
        other = {**headers, "X-Research-Scope": secrets.token_hex(32)}
        original = {"X-Research-Scope": scope, "X-Forwarded-User": "someone else"}
        argv = ["telegram", "export", "books"]
        with redirect_stderr(io.StringIO()) as logs, serve(None, tailnet=True, runner=capture) as address:
            status, job = request(address, "/v1/jobs", body={"argv": argv}, headers=headers)
            self.assertEqual(status, 202)
            path = f'/v1/jobs/{job["id"]}?wait=10'
            self.assertEqual(request(address, path, headers=other)[0], 404)
            status, terminal = request(address, path, headers=original)
            self.assertEqual((status, terminal["status"]), (200, "succeeded"))
            file_path = "/v1/files/" + terminal["result"]["file_id"]
            self.assertEqual(request(address, file_path, headers=other)[0], 404)
            self.assertEqual(request(address, file_path, headers=original), (200, b"abc"))
            copied = {"argv": ["brave", "search", "copied " + scope]}
            self.assertEqual(request(address, "/v1/jobs", body=copied, headers=headers)[0], 400)
        self.assertEqual(seen, [(argv, {})])
        self.assertNotIn(scope, logs.getvalue() + str(job) + str(terminal))

    def test_network_shares_admission_but_not_query_results(self):
        seen = []

        def capture(argv, settings, directory, seconds):
            seen.append(settings)
            return {"result": {"n": len(seen)}, "files": {}, "partial": False}

        body = {"argv": ["brave", "search", "same"]}
        with (
            patch("research_cli.hosted.server.Jobs", partial(Jobs, rate=2)),
            serve(None, tailnet=True, runner=capture) as address,
        ):
            for n in (1, 2):
                headers = {"X-Research-Scope": secrets.token_hex(32)}
                status, job = request(address, "/v1/jobs", headers=headers, body=body)
                self.assertEqual(status, 202)
                _, terminal = request(address, f'/v1/jobs/{job["id"]}?wait=10', headers=headers)
                self.assertEqual(terminal["result"], {"n": n})
            fresh = {"X-Research-Scope": secrets.token_hex(32)}
            self.assertEqual(request(address, "/v1/jobs", headers=fresh, body=body)[0], 429)
        self.assertEqual(seen, [{}, {}])


class TailnetProviderTests(unittest.TestCase):
    def test_tailnet_providers_are_filtered_per_operation_and_never_leak(self):
        settings = {"BRAVE_API_KEY": "synthetic-brave-key", "EXA_API_KEY": "synthetic-exa-key",
                    "TELEGRAM_SESSION": "synthetic-message-session"}
        seen = []
        serial = [0]

        def capture(argv, environ, directory, seconds):
            seen.append(environ)
            serial[0] += 1
            file_id = f"{serial[0]:032x}"
            (directory / "item").write_bytes(b"abc")
            return {"result": {"file_id": file_id}, "files": {file_id: "item"}, "partial": False}

        scope = secrets.token_hex(32)
        headers = {"X-Research-Scope": scope}
        other = {"X-Research-Scope": secrets.token_hex(32)}
        with redirect_stderr(io.StringIO()) as logs, serve(
            None, tailnet=True, providers=settings, runner=capture
        ) as address:
            for argv, expected in (
                (["brave", "search", "same"], {"BRAVE_API_KEY": "synthetic-brave-key"}),
                (["exa", "search", "same"], {"EXA_API_KEY": "synthetic-exa-key"}),
                (["telegram", "catalogs"], {}),
            ):
                with self.subTest(argv=argv):
                    status, job = request(address, "/v1/jobs", body={"argv": argv}, headers=headers)
                    self.assertEqual(status, 202)
                    path = f'/v1/jobs/{job["id"]}?wait=10'
                    self.assertEqual(request(address, path, headers=other)[0], 404)
                    status, terminal = request(address, path, headers=headers)
                    self.assertEqual((status, terminal["status"]), (200, "succeeded"))
                    self.assertEqual(seen.pop(), expected)
                    file_path = "/v1/files/" + terminal["result"]["file_id"]
                    self.assertEqual(request(address, file_path, headers=other)[0], 404)
                    self.assertEqual(request(address, file_path)[0], 401)
                    self.assertNotIn("synthetic", str(job) + str(terminal))
            self.assertEqual(request(address, "/v1/jobs", body={"argv": ["brave", "search", "q"]})[0], 401)
            self.assertNotIn("synthetic", logs.getvalue())


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        callers = callers_for(account("alice", self.a), account("bob", self.b))
        self.address = self.enterContext(serve(callers))

    def test_only_liveness_is_public(self):
        self.assertEqual(request(self.address, "/healthz"), (200, {"ok": True}))
        self.assertEqual(request(self.address, "/v1/capabilities", headers={"X-Research-Scope": "a" * 64})[0], 401)
        for token in (None, "wrong"):
            for path in ("/v1/capabilities", "/v1/jobs/missing", "/v1/files/missing"):
                self.assertEqual(request(self.address, path, token)[0], 401)
            self.assertEqual(request(self.address, "/v1/jobs", token, body=b"bad")[0], 401)
        status, info = request(self.address, "/v1/capabilities", self.a)
        self.assertEqual((status, info["api"], info["deadline_seconds"]), (200, "v1", 120))
        self.assertIn("search", info["commands"]["brave"])
        self.assertNotIn("login", info["commands"]["telegram"])
        self.assertNotIn(self.a, str(info))
        for token in (None, self.a):
            self.assertEqual(request(self.address, "/v1/capabilities", token,
                                     headers={"Tailscale-User-Login": "alice@example.org"})[0], 401)

    def test_ingress_mode_requires_a_private_unix_socket(self):
        from research_cli.hosted.server import Server

        registry = callers_for(*[{"id": user, "login": user + "@example.org", "providers": {}}
                                 for user in ("alice", "bob")], trusted_ingress=True)
        with self.assertRaises(ValueError):
            Server(("127.0.0.1", 0), registry)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edge.sock"
            with Server(path, registry) as server:
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

                def edge_request(*logins, job=None, scope=None):
                    with socket.socket(socket.AF_UNIX) as sock:
                        sock.settimeout(8)
                        sock.connect(str(path))
                        command = f"GET /v1/jobs/{job}" if job else "POST /v1/jobs"
                        body = b'' if job else b'{"argv":["telegram","catalogs"]}'
                        headers = "".join(f"Tailscale-User-Login: {login}\r\n" for login in logins)
                        if scope:
                            headers += f"X-Research-Scope: {scope}\r\n"
                        sock.sendall((f"{command} HTTP/1.0\r\n{headers}Content-Type: application/json\r\n"
                                      f"Content-Length: {len(body)}\r\n\r\n").encode() + body)
                        server.handle_request()
                        with http.client.HTTPResponse(sock) as response:
                            response.begin()
                            return response.status, json.loads(response.read())

                alice, bob = "alice@example.org", "bob@example.org"
                self.assertEqual(edge_request()[0], 401)
                scope = secrets.token_hex(32)
                self.assertEqual(edge_request(scope=scope)[0], 401)
                self.assertEqual(edge_request(alice, bob)[0], 401)
                self.assertEqual(edge_request("other@example.org")[0], 401)
                status, started = edge_request(alice, scope=scope)
                self.assertEqual(status, 202)
                self.assertEqual(edge_request(bob, job=started["id"], scope=scope)[0], 404)
                self.assertEqual(edge_request(alice, job=started["id"])[0], 200)
            self.assertFalse(path.exists())

    def test_invalid_requests_fail_before_queueing(self):
        for body in (b"\xff", b"[]", b'{"argv":[],"argv":["brave","search","x"]}',
                     {"argv": ["brave", "search", "x"], "user": "alice"}, {"argv": [1]},
                     {"argv": ["brave", "search", "hidden", "--base-url", "hidden"]},
                     {"argv": ["--timeout", "10", "telegram", "catalogs"]},
                     {"argv": ["telegram", "export", "hidden", "-o/tmp/hidden"]},
                     {"argv": ["feedback", "preview", "hidden"]}, {"argv": ["telegram", "login"]}):
            status, reply = request(self.address, "/v1/jobs", self.a, body=body)
            self.assertEqual(status, 400)
            self.assertNotIn("hidden", str(reply))
        for headers, code in (({"Content-Type": "text/plain"}, 415), ({"Content-Length": "50000"}, 413),
                              ({"Transfer-Encoding": "chunked"}, 400)):
            self.assertEqual(request(self.address, "/v1/jobs", self.a, body=b"{}", headers=headers)[0], code)
        self.assertEqual(request(self.address, "/v1/jobs", self.a, method="PATCH")[0], 405)

    def test_real_worker_and_private_long_poll(self):
        status, job = request(self.address, "/v1/jobs", self.a, body={"argv": ["brave", "search", "query"]})
        self.assertEqual(status, 202)
        path = "/v1/jobs/" + job["id"]
        self.assertEqual(request(self.address, path, self.b), request(self.address, "/v1/jobs/" + "0" * 32, self.a))
        self.assertEqual(request(self.address, path, self.b)[0], 404)
        self.assertEqual(request(self.address, path + "?wait=999", self.a)[0], 400)
        status, terminal = request(self.address, path + "?wait=10", self.a)
        self.assertEqual((status, terminal["status"], terminal["error"]["code"]), (200, "failed", "missing_key"))
        self.assertIn("brave", terminal["error"]["message"].lower())

    def test_worker_receives_only_settings_needed_for_the_operation(self):
        index = {"TGSTAT_IDR": "index-user", "TGSTAT_SIRK": "index-session"}
        messages = {"TELEGRAM_API_ID": "123456", "TELEGRAM_API_HASH": "synthetic-hash",
                    "TELEGRAM_SESSION": "message-session"}
        social = {"X_AUTH_TOKEN": "synthetic-user", "X_CT0": "synthetic-csrf"}
        registry = callers_for(account("alice", self.a, **index, **messages, **social))
        seen = []

        def capture(argv, settings, directory, seconds):
            seen.append(settings)
            return {"result": {}, "files": {}, "partial": False}

        with serve(registry, runner=capture) as address:
            for argv, allowed in [
                (["telegram", "catalogs"], {}),
                (["telegram", "export", "books"], index),
                (["telegram", "sources", "books"], index),
                (["telegram", "mentions", "books"], index),
                (["telegram", "search", "books"], index),
                (["telegram", "get", "https://t.me/fixturechan/12"], messages),
                (["telegram", "download", "https://t.me/fixturechan/12"], messages),
                (["telegram", "search", "books", "--media", "photo"], index | messages),
                (["telegram", "search", "books", "--download", "@files"], index | messages),
                (["x", "thread", "1234567"], {}),
                (["x", "search", "books"], social),
            ]:
                with self.subTest(argv=argv):
                    status, job = request(address, "/v1/jobs", self.a, body={"argv": argv})
                    self.assertEqual(status, 202)
                    _, terminal = request(address, f'/v1/jobs/{job["id"]}?wait=10', self.a)
                    self.assertEqual(terminal["status"], "succeeded")
                    self.assertEqual(seen.pop(), allowed)
