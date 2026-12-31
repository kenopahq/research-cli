"""Exercise the two shipped files from a different directory without site packages."""

import http.client
import io
import json
import os
import runpy
import secrets
import shlex
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from fixtures import TGSTAT_LIST_PAYLOAD, TGSTAT_TEXT, start_fixture_server
from research_cli import cli
from research_cli.hosted import dispatch
from research_cli.hosted.config import PROVIDER_KEYS
from research_cli.hosted.dispatch import execute, validate
from research_cli.http import HttpResponse, urllib_transport
from test_hosted_api import account, callers_for, request, serve

ROOT = Path(__file__).resolve().parents[1]
PAIR = ROOT / "skills" / "research-api"


class HostedEndToEnd(unittest.TestCase):
    def setUp(self):
        scratch = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cwd = scratch / "work"
        self.cwd.mkdir()
        self.archive = scratch / "client.tar.gz"
        subprocess.run([sys.executable, "-I", "-S", ROOT / "scripts/bundle-hosted.py", self.archive],
                       cwd=self.cwd, check=True, capture_output=True, timeout=10)
        bundle = scratch / "research-cli"
        bundle.mkdir(parents=True)
        with tarfile.open(self.archive) as tar:
            self.assertEqual(tar.getnames(), ["research-cli/SKILL.md", "research-cli/research_cli.py"])
            for entry in tar.getmembers():
                self.assertTrue(entry.isfile())
                path = Path(entry.name)
                data = tar.extractfile(entry).read()
                self.assertEqual(data, (PAIR / path.name).read_bytes())
                (scratch / path).write_bytes(data)
                (scratch / path).chmod(entry.mode)
        self.client = bundle / "research_cli.py"
        if os.name == "posix":
            self.assertTrue(os.access(self.client, os.X_OK))
        self.alice, self.bob = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.keys = dict(BRAVE_API_KEY="synthetic-brave-a", EXA_API_KEY="synthetic-exa",
                         TGSTAT_IDR="synthetic-user", TGSTAT_SIRK="synthetic-tgstat")
        registry = callers_for(account("alice", self.alice, **self.keys),
                               account("bob", self.bob, BRAVE_API_KEY="synthetic-brave-b"))
        upstream, self.origin = start_fixture_server()
        self.addCleanup(upstream.server_close)
        self.addCleanup(upstream.shutdown)
        self.submissions = []
        self.requests = []
        self.fail_page = False
        self.large_index = False
        self.address = self.enterContext(serve(registry, runner=self.run_fixture))
        self.url = "http://%s:%d" % self.address

    def transport(self, req):
        # Test-only transport: route the *actual* adapter request to the loopback fixtures.
        self.requests.append(req)
        url = urlsplit(req.url)
        if self.large_index and url.path == "/search/list":
            payload = dict(TGSTAT_LIST_PAYLOAD, hasMore=True, totalCount=5000)
            return HttpResponse(200, {}, json.dumps(payload).encode())
        if self.fail_page and url.path == "/search/list":
            if sum(urlsplit(r.url).path == url.path for r in self.requests) == 1:
                payload = dict(TGSTAT_LIST_PAYLOAD, hasMore=True, totalCount=2)
                return HttpResponse(200, {}, json.dumps(payload).encode())
            return HttpResponse(503, {}, b"private synthetic upstream diagnostic")
        target = self.origin + url.path + ("?" + url.query if url.query else "")
        return urllib_transport(replace(req, url=target), timeout=5)

    def run_fixture(self, argv, environ, directory, remaining):
        self.submissions.append((argv, environ))
        return execute(argv, environ, directory, transport=self.transport)

    def invoke(self, *args, token=None, url=None, expect=0):
        env = dict(PATH=os.defpath, HOME=str(self.cwd), TMPDIR=str(self.cwd),
                   RESEARCH_API_URL=url or self.url, RESEARCH_API_TOKEN=token or self.alice)
        result = subprocess.run([sys.executable, "-I", "-S", str(self.client), *args],
                                env=env, cwd=self.cwd, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, expect, result.stderr)
        for value in (self.alice, self.bob, *self.keys.values(), "private synthetic upstream diagnostic"):
            self.assertNotIn(value, result.stdout + result.stderr)
        if expect:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)
            return None, result.stderr
        return json.loads(result.stdout), result.stderr

    def test_search_contract_matches_native_json(self):
        for provider in ("brave", "exa", "telegram"):
            args = [provider, "search", "public library"]
            with self.subTest(provider=provider):
                expected = io.StringIO()
                status = cli.main(args, environ={**self.keys, "RESEARCH_CLI_NO_ENV_FILE": "1"},
                                  transport=self.transport, stdout=expected, spawn_update=lambda _: None)
                self.assertEqual(status, 0)
                actual, _ = self.invoke(*args)
                self.assertEqual(actual, json.loads(expected.getvalue()))
                self.assertTrue(actual["results"])

    def test_examples_are_accepted_by_the_shipped_server(self):
        client = runpy.run_path(str(self.client))
        self.assertEqual(client["COMMANDS"], {k: list(v) for k, v in dispatch.COMMANDS.items()})
        self.assertEqual(set(PROVIDER_KEYS), set(dispatch.COMMANDS))
        self.assertEqual(client["SWITCHES"] | client["OPTIONS"] | {"--download"}, dispatch._FLAGS)
        for line in (self.client.parent / "SKILL.md").read_text(encoding="utf-8").splitlines():
            if not line.startswith("research-cli "):
                continue
            argv = shlex.split(line)[1:]
            if client["local"](argv) is not None or argv == ["capabilities"]:
                continue
            with self.subTest(line=line):
                wire, _ = client["prepare"](argv)
                parsed = validate(wire)
                self.assertEqual(wire[:2], [parsed.provider, parsed.operation])

    def test_functional_probe_flags_missing_providers_without_leaking_data(self):
        for token, status, large in ((self.alice, 0, False), (self.bob, 1, False), (self.alice, 0, True)):
            with self.subTest(status=status, large_index=large):
                self.large_index = large
                proc = subprocess.run([sys.executable, "-I", "-S", ROOT / "scripts/probe-hosted.py",
                                       "brave", "exa", "telegram"], env={"RESEARCH_API_TOKEN": token,
                                       "RESEARCH_API_URL": self.url}, cwd=self.cwd,
                                      text=True, capture_output=True, timeout=30)
                self.assertEqual(proc.returncode, status, proc.stderr)
                self.assertEqual(json.loads(proc.stdout), {"brave": True, "exa": not status, "telegram": not status})
                self.assertEqual(proc.stderr, "")

    def test_same_query_different_callers_and_missing_provider(self):
        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(self.invoke, "brave", "search", "same", token=t) for t in (self.alice, self.bob)]
            self.assertEqual(jobs[0].result()[0], jobs[1].result()[0])
        self.assertCountEqual([r.headers["X-Subscription-Token"] for r in self.requests],
                              ["synthetic-brave-a", "synthetic-brave-b"])
        self.assertTrue(all(set(env) == {"BRAVE_API_KEY"} for _, env in self.submissions))
        for backend, label in (("telegram", "tgstat"), ("exa", "exa")):
            _, stderr = self.invoke(backend, "search", "same", token=self.bob, expect=2)
            self.assertIn(label, stderr.lower())
        self.invoke("brave", "search", "same", token=secrets.token_urlsafe(32), expect=2)
        self.assertEqual(len(self.requests), 2)

    def test_interrupted_second_page_preserves_results_and_warns(self):
        self.fail_page = True
        result, stderr = self.invoke("telegram", "search", "public library")
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["results"]), 1)
        self.assertIn("warning", stderr.lower())

    def test_export_bytes_and_private_file_route(self):
        target = self.cwd / "client only.xlsx"
        result, _ = self.invoke("telegram", "export", "books", "--output", str(target))
        self.assertEqual(Path(result["path"]), target)
        self.assertEqual(result["size"], target.stat().st_size)
        self.assertNotIn("/search/export/xls", [urlsplit(r.url).path for r in self.requests])
        with zipfile.ZipFile(target) as book:
            self.assertIsNone(book.testzip())
            self.assertIn(TGSTAT_TEXT.encode(), book.read("xl/worksheets/sheet1.xml"))
        self.assertEqual(self.submissions[0][0], ["telegram", "export", "books"])
        status, started = request(self.address, "/v1/jobs", self.alice,
                                  body={"argv": ["telegram", "export", "books"]})
        self.assertEqual(status, 202)
        status, job = request(self.address, "/v1/jobs/" + started["id"] + "?wait=10", self.alice)
        self.assertEqual((status, job["status"]), (200, "succeeded"))
        self.assertNotIn("files", job)
        file_path = "/v1/files/" + job["result"]["path"]["file_id"]
        self.assertEqual(request(self.address, file_path, self.bob)[0], 404)
        self.assertEqual(request(self.address, file_path)[0], 401)
        self.assertEqual(request(self.address, file_path, self.alice), (200, target.read_bytes()))

    def test_partial_export_keeps_the_public_page_and_warns(self):
        self.fail_page = True
        result, stderr = self.invoke("telegram", "export", "books", "--output", "partial.xlsx")
        self.assertIn("partial", stderr.lower())
        self.assertEqual(result["count"], 1)
        self.assertTrue(zipfile.is_zipfile(result["path"]))

    def test_subprocess_worker_offline_read(self):
        registry = callers_for(account("alice", self.alice))
        with serve(registry) as address:
            url = "http://%s:%d" % address
            data, _ = self.invoke("telegram", "catalogs", url=url)
            self.assertEqual(data["provider"], "tgstat")
            self.invoke("brave", "search", "no credentials", url=url, expect=2)

    def test_tailnet_bundle_and_worker_have_no_provider_accounts(self):
        client = runpy.run_path(str(self.client))
        with serve(None, tailnet=True) as address:
            env = {"RESEARCH_API_AUTH": "tailscale", "RESEARCH_API_URL": "https://%s:%d" % address,
                   "HOME": str(self.cwd), "TMPDIR": str(self.cwd)}
            # Only replace TLS at the fixture boundary. The bundled client must select HTTPS.
            with (
                patch.dict(os.environ, env, clear=True),
                patch.object(http.client, "HTTPSConnection", http.client.HTTPConnection),
            ):
                self.assertEqual(client["execute"](["capabilities"])["api"], "v1")
                self.assertEqual(client["execute"](["telegram", "catalogs"])["provider"], "tgstat")
                for argv in (["brave", "search", "q"], ["telegram", "search", "q"],
                             ["telegram", "get", "https://t.me/fixturechan/12"], ["x", "search", "q"]):
                    with self.subTest(argv=argv), self.assertRaisesRegex(client["Failure"], "missing_key"):
                        client["execute"](argv)
