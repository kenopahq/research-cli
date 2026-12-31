"""Run the manual check's inline Python offline. No runner or registry required."""

import io
import itertools
import json
import os
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, call, patch


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/registry-check.yml"
ENV = {
    "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main",
    "GITHUB_REPOSITORY": "kenopahq/research-cli", "GITHUB_REPOSITORY_ID": "1348607650",
    "DOCKERHUB_USERNAME": "fixture", "DOCKERHUB_TOKEN": 'offline-"$(&)',
}
AUTH = {"access_token": "opaque.offline-value", "url": "https://untrusted.invalid"}
REPO = {"namespace": "dublok", "name": "research-cli", "is_private": True,
        "permissions": {"read": True, "write": True}, "next": "https://untrusted.invalid"}


def response(data, status=200, **headers):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    headers.setdefault("Location", "https://untrusted.invalid")
    return Mock(status=status, read=io.BytesIO(raw).read, getheader=headers.get)


class RegistryCheckTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(WORKFLOW.is_file(), "missing manual registry check")
        self.header, body = WORKFLOW.read_text().split("        run: |\n")
        self.assertTrue(all(not line or line.startswith("          ") for line in body.splitlines()))
        self.assertNotIn("${{", body)
        self.step = compile(textwrap.dedent(body), str(WORKFLOW), "exec")

    def test_only_one_isolated_step_on_manual_main_in_the_registered_repository(self):
        # Pin the complete job envelope, including indentation, without a YAML dependency.
        self.assertEqual(self.header, textwrap.dedent("""\
            name: Registry check

            on:
              workflow_dispatch:

            permissions: {}

            jobs:
              check:
                if: >-
                  github.event_name == 'workflow_dispatch' &&
                  github.repository == 'kenopahq/research-cli' &&
                  github.repository_id == '1348607650' &&
                  github.ref == 'refs/heads/main'
                environment: research-image
                runs-on: ubuntu-24.04
                timeout-minutes: 2
                steps:
                  - name: Check private repository metadata
                    shell: python3 -I -S {0}
                    env:
                      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
                      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
            """))

    def check(self, *replies, flags="unknown unknown unknown", **overrides):
        env = {k: v for k, v in (ENV | overrides).items() if v is not None}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (patch.dict(os.environ, env, clear=True), patch("http.client.HTTPSConnection") as https,
              patch("socket.getaddrinfo", side_effect=AssertionError) as dns,
              patch("socket.socket", side_effect=AssertionError) as network,
              patch("builtins.open", side_effect=AssertionError) as files,
              redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(SystemExit) as exit):
            https.return_value.getresponse.side_effect = replies
            exec(self.step, {"__name__": "__main__"})
        dns.assert_not_called()
        network.assert_not_called()
        files.assert_not_called()
        private, read, write = flags.split()
        self.assertEqual(stdout.getvalue(), f"private={private} readable={read} writable={write}\n")
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(exit.exception.code, 0 if flags == "true true true" else 1)
        self.assertEqual(https.call_args_list, [call("hub.docker.com", timeout=10)] * len(replies))
        requests = https.return_value.request.call_args_list
        self.assertEqual(len(requests), len(replies))
        if requests:
            post = requests[0]
            self.assertEqual(post.args, ("POST", "/v2/auth/token"))
            self.assertEqual(set(post.kwargs), {"headers", "body"})
            self.assertEqual(post.kwargs["headers"], {"Content-Type": "application/json"})
            self.assertEqual(json.loads(post.kwargs["body"]), {"identifier": "fixture", "secret": ENV["DOCKERHUB_TOKEN"]})
        if len(requests) == 2:
            self.assertEqual(requests[1], call("GET", "/v2/namespaces/dublok/repositories/research-cli",
                                               headers={"Authorization": "Bearer " + AUTH["access_token"]}))

    def test_no_request_for_wrong_context_or_absent_assignment(self):
        for key in ENV:
            for bad in (None, "", "  "):
                with self.subTest(key=key, bad=bad):
                    self.check(**{key: bad})
        self.check(GITHUB_EVENT_NAME="push")
        self.check(GITHUB_REPOSITORY_ID="13486076500")
        self.check(GITHUB_REF="refs/heads/Main")
        self.check(GITHUB_REF="refs/tags/main")
        self.check(GITHUB_REPOSITORY="Kenopahq/research-cli")

    def test_only_three_explicit_true_flags_succeed(self):
        for private, read, write in itertools.product((False, True), repeat=3):
            data = REPO | {"is_private": private, "permissions": {"read": read, "write": write}}
            flags = f"{private} {read} {write}".lower()
            with self.subTest(flags=flags):
                self.check(response(AUTH), response(data), flags=flags)

    def test_invalid_or_missing_flags_are_unknown_without_fallbacks(self):
        for bad in (None, 0, 1, "true", "false", [True], {"allowed": True}):
            with self.subTest(bad=bad):
                self.check(response(AUTH), response(REPO | {"is_private": bad}), flags="unknown true true")
                self.check(response(AUTH), response(REPO | {"permissions": {"read": bad, "write": bad}}),
                           flags="true unknown unknown")
        for bad in (None, [], {"push": True, "pull": True, "admin": True}):
            self.check(response(AUTH), response(REPO | {"permissions": bad}), flags="true unknown unknown")
        self.check(response(AUTH), response(REPO | {"permissions": {"read": True}}), flags="true true unknown")
        self.check(response(AUTH), response({"namespace": "dublok", "name": "research-cli"}))

    def test_exact_repository_identity_is_required(self):
        for field in ("namespace", "name"):
            for bad in (None, REPO[field].upper(), "other"):
                self.check(response(AUTH), response(REPO | {field: bad}))

    def test_only_an_unambiguous_opaque_access_token_reaches_the_get(self):
        self.check(response({"token": "fallback"}))
        for bad in (None, "", "  ", 1, True, {}, "bad\r\n header", "bad token"):
            self.check(response({"access_token": bad, "token": "fallback"}))
        self.check(response(b'{"access_token":"first","access_token":"second"}'))

    def test_malformed_and_ambiguous_documents_fail_closed(self):
        for raw in (b"\xff", b"{", b"[]", b"null", b"offline-error"):
            self.check(response(raw))
            self.check(response(AUTH), response(raw))
        valid = json.dumps(REPO).encode()
        for raw in (valid + b"{}", valid.replace(b'"read": true', b'"read": false,"read": true'),
                    b'{"namespace":"other",' + valid[1:], b'{"extra":NaN,' + valid[1:]):
            self.check(response(AUTH), response(raw))

    def test_incomplete_or_oversized_documents_fail_even_with_valid_json(self):
        raw = json.dumps(REPO).encode()
        self.check(response(AUTH), response(raw, **{"Content-Length": str(len(raw))}), flags="true true true")
        self.check(response(AUTH, **{"Content-Length": "4096"}))
        self.check(response(AUTH), response(REPO, **{"Content-Length": "4096"}))
        self.check(response(AUTH), response(raw + b" " * 1_048_576))

    def test_no_redirect_retry_or_error_output_at_either_stage(self):
        for status in (201, 301, 302, 307, 308, 401, 403, 404, 429, 500):
            with self.subTest(status=status):
                self.check(response(AUTH, status))
                self.check(response(AUTH), response(REPO, status))
        self.check(TimeoutError(ENV["DOCKERHUB_TOKEN"]))
        self.check(response(AUTH), OSError(AUTH["access_token"]))
