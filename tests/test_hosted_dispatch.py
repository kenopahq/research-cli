"""Hosted requests exercise the shipped parser and adapters, without network I/O."""

import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from research_cli import cli, http, keys
from research_cli.hosted import dispatch
from research_cli.http import HttpResponse
from research_cli.providers import telegram, tgstat
from tests import fixtures as f
from tests.test_telegram import FakeClient, _channel, _msg, _user
from tests.test_tgstat import ScriptedTransport


INDEX = {"TGSTAT_IDR": "fixture-idr", "TGSTAT_SIRK": "fixture-sirk"}
SESSION = {
    "TELEGRAM_API_ID": "123456",
    "TELEGRAM_API_HASH": "fixture-hash",
    "TELEGRAM_SESSION": "fixture-session",
}


def document(name="notes.pdf", size=4):
    doc = SimpleNamespace(size=size, attributes=[SimpleNamespace(file_name=name)])
    return _msg(media=SimpleNamespace(document=doc))


def channel_client(**overrides):
    return FakeClient(**{
        "ResolveUsernameRequest": lambda request: SimpleNamespace(
            peer=SimpleNamespace(channel_id=99), chats=[_channel()]
        ),
        "get_messages": lambda peer, ids: document(),
        "download_media": lambda msg, file: file.write(b"data"),
        **overrides,
    })


class HostedDispatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def execute(self, argv, env, *responses):
        self.transport = ScriptedTransport(*responses)
        return dispatch.execute(argv, env, self.folder, transport=self.transport)

    def test_allowed_commands_and_native_timeouts(self):
        self.assertEqual(dispatch.COMMANDS, {
            "bgpt": ("search",), "brave": ("search", "llm-context"),
            "exa": ("search", "contents"), "firecrawl": ("search", "scrape", "papers"),
            "reddit": ("search", "thread", "subreddit"), "x": ("search", "thread"),
            "telegram": ("search", "sources", "mentions", "export", "catalogs", "get", "download"),
        })
        for argv, timeout in [
            (["--timeout", "0.5", "brave", "search", "feedback"], 0.5),
            (["brave", "search", "basic research"], 60),
            (["x", "search", "from:user", "--timeout=120", "--fields", "text,id"], 120),
            (["telegram", "search", "news", "--download", "@files"], 60),
            (["telegram", "get", "12345", "--chat", "@news"], 60),
        ]:
            with self.subTest(argv=argv):
                parsed = dispatch.validate(argv)
                self.assertIsInstance(parsed, argparse.Namespace)
                self.assertEqual(parsed.timeout, timeout)

    def test_invalid_requests_are_quiet_and_do_not_dispatch(self):
        blocked = [
            None, [], {}, "brave search words", ["x", "search", 5], ["x", "search", ""],
            ["feedback", "preview"], ["help", "keys"], ["--version"], ["--self-update"],
            ["--self-update", "exa", "search", "q"], ["malpedia", "version"],
            ["sploitus", "latest"], ["exploitdb", "latest"], ["firecrawl", "map", "https://example.org"],
            ["firecrawl", "papers", "read", f.PAPER_ID], ["telegram", "login"],
            ["telegram", "history", "@public"], ["telegram", "me"], ["telegram", "discover", "q"],
            ["--base-url=https://example.org", "brave", "search", "q"],
            ["brave", "search", "q", "--base-url", "https://example.org"],
            ["brave", "search", "q", "--base=https://example.org"],
            ["brave", "search", "q", "--cou=1"], ["brave", "search", "q", "-h"],
            ["brave", "search", "--help"], ["telegram", "search", "q", "--private"],
            ["telegram", "search", "q", "--allow-large"], ["telegram", "search", "q", "--down", "@files"],
            ["telegram", "search", "q", "--download=@files"],
            ["telegram", "search", "q", "--download", "/tmp", "--download", "@files"],
            ["telegram", "export", "q", "--output", ""], ["telegram", "export", "q", "-o/tmp"],
            ["telegram", "download", f.TGSTAT_LINK, "--output=local"],
            ["telegram", "download", "t.me/c/12/3"], ["telegram", "get", "t.me/+invitelink/10"],
            ["telegram", "get", "12", "--chat", "t.me/joinchat/invitelink"],
            ["telegram", "get", "12", "--chat", "123456"],
            ["telegram", "search", "q", "--start=not-a-date"],
            ["telegram", "get", "12", "--chat", "-1234567"],
            ["exa", "contents", "file:///etc/hosts"], ["firecrawl", "scrape", "https://u:pw@example.org"],
            ["exa", "search", "BRAVE_API_KEY=do-not-echo"], ["brave", "search", "Bearer do-not-echo"],
            ["brave", "search", "Basic YTpi"], ["firecrawl", "papers", "inspect", ".."],
            ["exa", "search", "ok", "--api-key=do-not-echo"], ["x", "search", "bad\0value"],
            ["x", "search", "q", "--count=0"], ["bgpt", "search", "q", "--num-results=999999"],
            ["reddit", "thread", "abc123", "--depth=-1"], ["reddit", "search", "q", "--limit=101"],
            ["firecrawl", "papers", "search", "q", "--k=99999"],
            ["telegram", "search", "q", "--limit=1001"], ["telegram", "search", "q", "--jobs=9"],
            ["telegram", "search", "q", "--offset=1000"],
            *(["x", "search", "q", f"--timeout={n}"] for n in ("nan", "inf", "-1", "0", "120.001")),
        ]
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), patch.object(cli, "_dispatch") as run:
            for argv in blocked:
                with self.subTest(argv=argv):
                    with self.assertRaises(ValueError) as caught:
                        dispatch.validate(argv)
                    self.assertNotIn("do-not-echo", str(caught.exception))
                    response = self.execute(argv, {})
                    self.assertEqual(response["error"]["code"], "bad_request")
                    self.assertNotIn("do-not-echo", str(response))
        run.assert_not_called()
        self.assertEqual(output.getvalue(), "")

    def test_key_isolation_and_native_brave_request(self):
        env = {"BRAVE_SEARCH_API_KEY": "fixture-brave", "RESEARCH_CLI_BASE_URL": "https://ignored.invalid",
               "RESEARCH_CLI_NO_ENV_FILE": "0", "RESEARCH_CLI_ENV_FILE": "/unused"}
        argv = ["brave", "search", "portable bikes", "--country", "us", "--count=2"]
        with patch.object(cli, "main") as main, patch.object(cli, "load_provider_keys") as load:
            response = self.execute(argv, env, f.BRAVE_PAYLOAD)
        main.assert_not_called()
        load.assert_not_called()
        self.assertEqual(env["RESEARCH_CLI_NO_ENV_FILE"], "0")
        req, = self.transport.requests
        self.assertEqual(req.method, "GET")
        url = urlsplit(req.url)
        self.assertEqual((url.hostname, url.path), ("api.search.brave.com", "/res/v1/web/search"))
        self.assertEqual(parse_qs(url.query), {"q": ["portable bikes"], "count": ["2"], "country": ["us"]})
        self.assertEqual(req.headers["X-Subscription-Token"], "fixture-brave")
        self.assertEqual(response, {"result": {"provider": "brave", "operation": "search",
                                              "results": f.BRAVE_PAYLOAD["web"]["results"]},
                                    "files": {}, "partial": False})

    def test_native_reads_and_papers_operations(self):
        env = {**INDEX, "BRAVE_API_KEY": "fixture-credential", "X_CT0": "fake-csrf", "X_AUTH_TOKEN": "fake-auth",
               "EXA_API_KEY": "fixture-exa", "FIRECRAWL_API_KEY": "fixture-firecrawl",
               "REDDIT_CLIENT_ID": "fixture-id", "REDDIT_CLIENT_SECRET": "fixture-client-secret"}
        for argv, payloads, expected in [
            (["bgpt", "search", "weather"], [f.BGPT_PAYLOAD], f.BGPT_TITLE),
            (["brave", "llm-context", "weather"], [f.BRAVE_LLM_PAYLOAD], f.BRAVE_LLM_TEXT),
            (["exa", "search", "weather"], [f.EXA_SEARCH_PAYLOAD], f.EXA_SEARCH_TITLE),
            (["exa", "contents", f.EXA_CONTENTS_URL], [f.EXA_CONTENTS_PAYLOAD], f.EXA_CONTENTS_TEXT),
            (["firecrawl", "search", "weather"], [f.FIRECRAWL_SEARCH_PAYLOAD], f.FIRECRAWL_SEARCH_TITLE),
            (["firecrawl", "scrape", f.FIRECRAWL_SCRAPE_URL], [f.FIRECRAWL_SCRAPE_PAYLOAD], f.FIRECRAWL_SCRAPE_MD),
            (["firecrawl", "papers", "search", "weather"], [f.PAPERS_SEARCH_PAYLOAD], f.PAPER_TITLE),
            (["firecrawl", "papers", "inspect", f.PAPER_ID], [f.PAPERS_INSPECT_PAYLOAD], f.PAPER_ABSTRACT),
            (["firecrawl", "papers", "read", f.PAPER_ID, "--question", "what?"], [f.PAPERS_READ_PAYLOAD], f.PAPER_PASSAGE),
            (["firecrawl", "papers", "related", f.PAPER_ID, "--intent", "climate"], [f.PAPERS_RELATED_PAYLOAD], f.PAPERS_RELATED_TITLE),
            (["reddit", "thread", f.REDDIT_POST_ID], [f.REDDIT_TOKEN_PAYLOAD, f.REDDIT_THREAD_PAYLOAD], f.REDDIT_REPLY_BODY),
            (["reddit", "search", "weather"], [f.REDDIT_TOKEN_PAYLOAD, f.REDDIT_SEARCH_PAYLOAD], f.REDDIT_TITLE),
            (["reddit", "subreddit", "science"], [f.REDDIT_TOKEN_PAYLOAD, f.REDDIT_SEARCH_PAYLOAD], f.REDDIT_TITLE),
            (["x", "search", "weather"], [f.X_HOME_HTML, f.X_ONDEMAND_JS, f.X_MAIN_JS, f.X_SEARCH_PAYLOAD], f.X_TEXT),
            (["x", "thread", f.X_TWEET_ID], [f.FX_CONVERSATION_PAYLOAD], f.X_FX_REPLY_TEXT),
            (["telegram", "catalogs"], [], "countries"),
            (["telegram", "sources", "q"], [f.TGSTAT_SEARCH_PAGE, f.TGSTAT_SOURCES_HTML], "Fixture Source"),
            (["telegram", "mentions", "q"], [f.TGSTAT_SEARCH_PAGE, f.TGSTAT_MENTIONS_PAYLOAD], "reach"),
        ]:
            with self.subTest(argv=argv):
                response = self.execute(argv, env, *payloads)
                self.assertIn(expected, str(response["result"]))
                self.assertFalse(response["partial"])
                self.assertEqual(response["files"], {})
                self.assertEqual(len(self.transport.requests), len(payloads))

    def test_named_missing_keys_and_no_session_discovery(self):
        env = {"TELEGRAM_SESSION_FILE": "/unused", "TELEGRAM_API_ID": "1", "TELEGRAM_API_HASH": "fixture-hash"}
        with patch.object(keys, "default_env_path") as discovery:
            for argv, backend in [
                (["brave", "search", "q"], "brave"), (["telegram", "search", "q"], "tgstat"),
                (["telegram", "export", "q"], "tgstat"), (["telegram", "get", f.TGSTAT_LINK], "telegram"),
            ]:
                with self.subTest(argv=argv):
                    error = self.execute(argv, env)["error"]
                    self.assertEqual(error["code"], "missing_key")
                    self.assertIn(backend, error["message"])
                    self.assertEqual(self.transport.requests, [])
            error = self.execute(["telegram", "search", "q", "--download", "@files"], INDEX | env)["error"]
            self.assertEqual(error["code"], "missing_key")
            self.assertIn("telegram", error["message"])
            self.assertEqual(self.transport.requests, [])
        discovery.assert_not_called()

    def test_missing_transport_never_reaches_urllib(self):
        with patch.object(http, "urllib_transport") as send:
            response = dispatch.execute(["bgpt", "search", "q"], {}, self.folder)
        self.assertEqual(response["error"]["code"], "provider_error")
        send.assert_not_called()

    def test_scraped_json_is_data_not_an_artifact_or_partial_error(self):
        arbitrary = {"path": "not-an-artifact", "error": "a topic", "download": {"filename": "article"}}
        response = self.execute(["firecrawl", "scrape", f.FIRECRAWL_SCRAPE_URL, "--formats", "json"],
                                {"FIRECRAWL_API_KEY": "fixture-key"}, {"data": {"json": arbitrary}})
        self.assertEqual(response["result"]["results"][0]["json"], arbitrary)
        self.assertFalse(response["partial"])
        self.assertEqual(response["files"], {})

    def test_errors_and_reflected_operator_keys_do_not_escape(self):
        env = {"BRAVE_API_KEY": "fixture-operator-secret"}
        for payload in [HttpResponse(503, {}, f"{self.folder}/file: private body".encode()),
                        {"results": [{"title": "reflected fixture-operator-secret"}]}]:
            with self.subTest(payload=payload):
                response = self.execute(["brave", "search", "q"], env, payload)
                self.assertNotIn("fixture-operator-secret", str(response))
                self.assertNotIn("private body", str(response))
                self.assertNotIn(str(self.folder), str(response))
                if isinstance(payload, HttpResponse):
                    self.assertEqual(response["error"]["code"], "provider_error")
                    self.assertIn("brave", response["error"]["message"])
        error = self.execute(["brave", "search", "use fixture-operator-secret"], env)["error"]
        self.assertEqual(error["code"], "bad_request")
        self.assertEqual(self.transport.requests, [])

    def test_tgstat_retains_partial_page_but_not_first_page_failure(self):
        argv = ["telegram", "search", "weather"]
        failed = HttpResponse(500, {}, b"private body")
        response = self.execute(argv, INDEX, f.TGSTAT_SEARCH_PAGE, {**f.TGSTAT_LIST_PAYLOAD, "hasMore": True}, failed)
        self.assertTrue(response["partial"])
        self.assertTrue(response["result"]["truncated"])
        self.assertEqual(response["result"]["results"][0]["text"], f.TGSTAT_TEXT)
        first = self.execute(argv, INDEX, f.TGSTAT_SEARCH_PAGE, failed)
        self.assertEqual(first["error"]["code"], "provider_error")
        self.assertIn("tgstat", first["error"]["message"])
        self.assertNotIn("private body", str(first))

    def assert_artifact(self, response, record, name, data):
        artifact = record["path"]
        self.assertRegex(artifact["file_id"], r"^[0-9a-f]{32}$")
        self.assertEqual(artifact, {"file_id": artifact["file_id"], "name": name, "size": len(data)})
        self.assertEqual(response["files"], {artifact["file_id"]: name})
        self.assertEqual((self.folder / name).read_bytes(), data)
        self.assertNotIn(str(self.folder), json.dumps(response))

    def test_tgstat_export_writes_bytes_and_reports_only_an_opaque_handle(self):
        reply = HttpResponse(200, {"Content-Disposition": 'attachment; filename="Climate report.xlsx"'}, f.TGSTAT_XLSX_BYTES)
        response = self.execute(["telegram", "export", "climate"], INDEX, f.TGSTAT_SEARCH_PAGE, reply)
        self.assertFalse(response["partial"])
        self.assert_artifact(response, response["result"], "Climate report.xlsx", f.TGSTAT_XLSX_BYTES)
        self.assertEqual(urlsplit(self.transport.requests[-1].url).path, "/search/export/xls")

    def test_unsafe_export_names_and_oversized_exports_never_write(self):
        for name in ("..", "../outside.xlsx", "C:\\bad.xlsx", "a%00b", ".hidden", "bad%0Aname.xlsx"):
            with self.subTest(name=name):
                reply = HttpResponse(200, {"Content-Disposition": f'attachment; filename="{name}"'}, f.TGSTAT_XLSX_BYTES)
                response = self.execute(["telegram", "export", "q"], INDEX, f.TGSTAT_SEARCH_PAGE, reply)
                self.assertEqual(response["error"]["code"], "provider_error")
                self.assertEqual(list(self.folder.iterdir()), [])
        response = self.execute(["telegram", "export", "q"], INDEX, f.TGSTAT_SEARCH_PAGE,
                                bytes(tgstat.DEFAULT_MAX_BYTES + 1))
        self.assertEqual(response["error"]["code"], "provider_error")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_export_cannot_publish_an_upstream_error_page(self):
        response = self.execute(["telegram", "export", "q"], INDEX, f.TGSTAT_SEARCH_PAGE,
                                "<html>private upstream login error</html>")
        self.assertEqual(response["error"]["code"], "provider_error")
        self.assertNotIn("private upstream", str(response))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_public_message_and_file_with_no_session_persistence(self):
        env = {**SESSION, "TELEGRAM_SESSION_FILE": "/unused"}
        with patch.object(telegram, "default_client", return_value=channel_client()) as client, \
             patch.object(telegram, "_string_to_sqlite") as save:
            response = self.execute(["telegram", "get", f.TGSTAT_LINK], env)
            self.assertEqual(response["result"]["message"]["text"], "hello llvm")
            response = self.execute(["telegram", "download", f.TGSTAT_LINK], env)
        self.assertIsNone(client.call_args.kwargs["session_file"])
        save.assert_not_called()
        self.assert_artifact(response, response["result"], "notes.pdf", b"data")

    def test_private_user_is_rejected_before_fetch_and_native_default_returns(self):
        fetched = []
        client = FakeClient(
            ResolveUsernameRequest=lambda request: SimpleNamespace(peer=SimpleNamespace(user_id=7), users=[_user()]),
            get_messages=lambda peer, ids: fetched.append(ids) or _msg(),
        )
        with patch.object(telegram, "default_client", return_value=client):
            reply = self.execute(["telegram", "get", "t.me/alice/11"], SESSION)
            self.assertEqual(reply["error"]["code"], "provider_error")
            self.assertEqual(fetched, [])
            # The scoped policy must be gone even after an exception.
            telegram.get("t.me/alice/11", api_id=1, api_hash="fake", session="fake")
        self.assertEqual(fetched, [11])

    def test_unsafe_media_metadata_stops_before_transfer(self):
        writes = []
        for message in (document("../escape"), document("bad\\name"), document(size=tgstat.DEFAULT_MAX_BYTES + 1)):
            with self.subTest(message=message):
                client = channel_client(get_messages=lambda *args: message,
                                        download_media=lambda *args: writes.append(True))
                with patch.object(telegram, "default_client", return_value=client):
                    response = self.execute(["telegram", "download", f.TGSTAT_LINK], SESSION)
                self.assertIn("telegram", response["error"]["message"])
        self.assertEqual(writes, [])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_batch_keeps_real_file_and_redacts_missing_message(self):
        def get(peer, ids):
            if ids == 13:
                raise OSError(f"{self.folder}/secret: fixture-session")
            return document()

        second = f.TGSTAT_POST_HTML.replace("/12", "/13").replace(str(f.TGSTAT_POST_ID), "2")
        payload = {**f.TGSTAT_LIST_PAYLOAD, "html": f.TGSTAT_POST_HTML + second}
        with patch.object(telegram, "default_client", return_value=channel_client(get_messages=get)):
            response = self.execute(["telegram", "search", "q", "--download", "@files"],
                                    INDEX | SESSION, f.TGSTAT_SEARCH_PAGE, payload)
        self.assertTrue(response["partial"])
        first, second = response["result"]["results"]
        self.assert_artifact(response, first["telegram"]["download"], "notes.pdf", b"data")
        self.assertIn("telegram", second["telegram"]["error"])
        self.assertNotIn("fixture-session", str(response))

    def test_batch_quota_counts_actual_bytes_across_files(self):
        second = f.TGSTAT_POST_HTML.replace("/12", "/13").replace(str(f.TGSTAT_POST_ID), "2")
        payload = {**f.TGSTAT_LIST_PAYLOAD, "html": f.TGSTAT_POST_HTML + second}
        client = channel_client(get_messages=lambda peer, ids: document(f"{ids}.pdf", 1))
        with patch.object(telegram, "default_client", return_value=client), \
             patch.object(tgstat, "DEFAULT_MAX_BYTES", 7):
            response = self.execute(["telegram", "search", "q", "--jobs=1", "--download", "@files"],
                                    INDEX | SESSION, f.TGSTAT_SEARCH_PAGE, payload)
        self.assertTrue(response["partial"])
        self.assertEqual(len(response["files"]), 1)
        self.assertEqual([p.name for p in self.folder.iterdir()], ["12.pdf"])
