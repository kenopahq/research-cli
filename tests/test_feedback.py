from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from research_cli import __version__, cli, feedback
from research_cli.http import HttpResponse


COMMAND = ["feedback", "preview", "--channel", "research-cli"]
BUG = [*COMMAND, "--type", "bug", "--title", "Heading missing", "--actual", "Data first", "--expected", "Heading first"]
PREVIEW = {"status": "preview", "channel": "research-cli", "kind": "challenge", "version": __version__}


class PreviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.prefix = self.home / ".local/share/research-cli/feedback/0.1.0"
        self.prefix.mkdir(parents=True)
        self.enterContext(patch.dict(os.environ, {
            "HOME": str(self.home), "PATH": "/untrusted", "NODE_OPTIONS": "synthetic",
            "FEEDBACK_PROFILE": "synthetic", "FEEDBACK_KEY_RESEARCH_CLI": "synthetic",
            "BRAVE_API_KEY": "synthetic", "RESEARCH_CLI_BASE_URL": "https://example.invalid",
        }, clear=True))
        self.run_client = self.enterContext(patch.object(subprocess, "run"))
        self.run_client.return_value = subprocess.CompletedProcess([], 0, json.dumps(PREVIEW).encode())
        for name in ("load_provider_keys", "run_self_update", "hold_running_install_lock", "_schedule_update"):
            spy = self.enterContext(patch.object(cli, name))
            self.addCleanup(spy.assert_not_called)

    def invoke(self, argv: list[str], code: int) -> tuple[str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = cli.main(argv, transport=Mock(side_effect=AssertionError("unexpected HTTP")))
        self.assertEqual(result, code)
        if code:
            self.assertEqual(out.getvalue(), "")
            self.assertNotIn("synthetic", err.getvalue())
        else:
            self.assertEqual(err.getvalue(), "")
        return out.getvalue(), err.getvalue()

    @unittest.skipUnless(sys.platform in ("darwin", "linux"), "POSIX runner")
    def test_exact_argv_no_shell_or_caller_environment(self) -> None:
        literal = "$(echo sample); --live *"
        out, _ = self.invoke([*BUG, "--tried", literal], 0)
        self.assertEqual(json.loads(out), {"status": "preview", "channel": "research-cli"})
        self.run_client.assert_called_once()
        (argv,), options = self.run_client.call_args
        self.assertEqual(argv, [
            str(self.prefix / "node_modules/.bin/feedback"), "report", "--dry-run",
            "--channel=research-cli", "--type=bug", "--title=Heading missing",
            "--expected=Heading first", "--actual=Data first", f"--tried={literal}",
        ])
        self.assertIs(options["shell"], False)
        self.assertGreater(options["timeout"], 90)
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertEqual(options["stderr"], subprocess.DEVNULL)
        env = options["env"]
        self.assertEqual(set(env), {"HOME", "PATH", "FEEDBACK_PROFILE"})
        self.assertEqual(env["PATH"], str(self.prefix / "bin"))
        self.assertEqual(json.loads(env["FEEDBACK_PROFILE"]), {
            "agent": "research-cli-agent", "project": "research-cli", "default": "research-cli",
            "channels": [{"name": "research-cli", "version": __version__}],
        })

    def test_help_unknown_flags_and_global_options_cannot_start_anything(self) -> None:
        out, _ = self.invoke([*COMMAND[:2], "--help"], 0)
        self.assertIn("--tried", out)
        for argv in (
            ["feedback", "flush"], ["feedback", "report"], ["feedback", "preview"],
            [*BUG, "--repo=synthetic"], [*BUG, "--key=synthetic"], [*BUG, "--live"],
            [*BUG, "--base-url=synthetic"], ["--base-url=synthetic", *BUG], ["--timeout", "3", *BUG],
            ["--self-update", *BUG], [*BUG, "--self-update"], [*BUG, "--tri=synthetic"],
            ["--key", "synthetic", *BUG], ["--self-update", "--repo", "synthetic", *BUG],
            [*BUG, "--channel", "synthetic"], [*BUG, "--type", "improvement"],
        ):
            with self.subTest(argv=argv):
                self.invoke(argv, 2)
        self.run_client.assert_not_called()

    def test_invalid_or_sensitive_text_never_reaches_a_child_or_error_log(self) -> None:
        for name, value in (
            ("title", "ab"), ("title", "x" * 121), ("title", "one\ntwo"), ("title", "one\u2028two"),
            ("actual", "  "), ("expected", ""), ("tried", "x" * 20_001), ("actual", "x" * 20_001),
            ("title", "synthetic@example.test"), ("actual", "Authorization: Bearer synthetic"),
            ("expected", "api_key=synthetic"), ("tried", "cookie: synthetic"),
            ("actual", "Basic dXNlcjpwYXNz"), ("tried", "--password synthetic"),
            ("actual", "https://synthetic.invalid"), ("actual", "diff --git a/synthetic b/file"),
            ("tried", "prompt: synthetic"), ("actual", "Traceback (synthetic)"),
        ):
            with self.subTest(name=name, length=len(value)):
                argv = BUG.copy()
                if name == "tried":
                    argv.extend(["--tried", value])
                else:
                    argv[argv.index(f"--{name}") + 1] = value
                self.invoke(argv, 2)
        for name in ("channel", "type", "title", "actual", "expected"):
            i = BUG.index(f"--{name}")
            self.invoke(BUG[:i] + BUG[i + 2:], 2)
        self.run_client.assert_not_called()

    def test_provider_assignments_are_rejected_before_launch(self) -> None:
        for name in (
            "X_CT0", "ct0", "TGSTAT_IDR", "tgstat_idrk", "TGSTAT_SIRK", "_tgstat_csrk",
            "TGSTAT_SETTINGS", "TELEGRAM_API_HASH", "TELEGRAM_API_ID", "TELEGRAM_SESSION_FILE",
            "TELEGRAM_PHONE", "TELEGRAM_PHONE_CODE_HASH", "TELEGRAM_SESSION",
            "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "FEEDBACK_KEY_RESEARCH_CLI",
        ):
            with self.subTest(name=name):
                self.invoke([*BUG, "--tried", f"{name}=synthetic-example"], 2)
        self.run_client.assert_not_called()

    def test_login_options_in_prose_are_rejected_before_launch(self) -> None:
        for flag in ("phone", "code", "phone-code-hash", "password", "session", "api-id", "api-hash"):
            for separator in (" ", "="):
                with self.subTest(flag=flag, separator=separator):
                    evidence = f"Telegram login --{flag}{separator}synthetic-example"
                    self.invoke([*BUG, "--tried", evidence], 2)
        self.run_client.assert_not_called()

    def test_basic_prose_is_not_authentication(self) -> None:
        with patch.object(feedback, "_run", return_value=self.run_client.return_value):
            self.invoke([*BUG, "--tried", "Basic usage succeeds"], 0)

    def test_only_workaround_can_omit_expected(self) -> None:
        with patch.object(feedback, "_run") as run:
            for category in ("bug", "failure", "instructions", "blocked", "workaround"):
                argv = [*COMMAND, "--type", category, "--title", "x" * 120, "--actual", "x" * 20_000]
                if category != "workaround":
                    self.invoke(argv, 2)
                    continue
                run.return_value = subprocess.CompletedProcess([], 0, json.dumps({**PREVIEW, "kind": "note"}).encode())
                self.invoke(argv, 0)
            run.assert_called_once()
            self.assertFalse(any(arg.startswith("--expected") for arg in run.call_args.args[0]))

    @unittest.skipUnless(sys.platform in ("darwin", "linux"), "POSIX runner")
    def test_overlapping_previews_cannot_launch_a_second_client(self) -> None:
        import fcntl

        lock = os.open(self.prefix.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.invoke(BUG, 1)
            self.run_client.assert_not_called()
        finally:
            os.close(lock)
        self.invoke(BUG, 0)
        self.run_client.assert_called_once()

    def test_missing_client_timeout_and_unexpected_results_are_not_retried(self) -> None:
        errors = [FileNotFoundError("synthetic"), subprocess.TimeoutExpired("synthetic", 100)]
        for code, output in (
            (0, b"synthetic"), (0, b"\xff"), (0, b"[]"), (0, b"{}\n{}"),
            (1, json.dumps(PREVIEW).encode()), (0, b'{"status":"preview","status":"preview"}'),
            (1, b'{"status":"error","reason":"synthetic"}'),
            (0, json.dumps({**PREVIEW, "extra": float("nan")}).encode()),
            (0, json.dumps({**PREVIEW, "extra": float("inf")}).encode()),
            (0, json.dumps(PREVIEW).encode()[:-1] + b', "status":"preview"}'),
            (0, json.dumps({**PREVIEW, "version": "0.0.0"}).encode()),
            (0, json.dumps({**PREVIEW, "kind": "note"}).encode()),
            (0, json.dumps({**PREVIEW, "channel": "synthetic"}).encode()),
            (0, json.dumps({**PREVIEW, "receipt": "a" * 64}).encode()),
            (0, json.dumps({"status": "delivered", "channel": "research-cli", "pending": 0,
                            "action": "opened", "receipt": "a" * 64}).encode()),
            (0, b'{"status":"empty","channel":"research-cli","pending":0}'),
            (2, b'{"status":"queued","channel":"research-cli","pending":1,"retryAfter":5}'),
            (1, b'{"status":"rejected","channel":"research-cli","pending":0}'),
        ):
            errors.append(subprocess.CompletedProcess([], code, output, b"synthetic"))
        for outcome in errors:
            with self.subTest(outcome=outcome), patch.object(feedback, "_run", side_effect=[outcome]) as run:
                _, err = self.invoke(BUG, 1)
                self.assertIn("do not retry", err)
                run.assert_called_once()


class ResultContractTests(unittest.TestCase):
    def parse(self, code, status, **fields):
        obj = {"channel": "research-cli", "status": status, "pending": 0, **fields}
        return feedback._result(code, json.dumps(obj).encode(), "challenge")

    def test_safe_receipts_and_refusals(self) -> None:
        for action in ("opened", "commented", "accepted"):
            result = self.parse(0, "delivered", action=action, receipt="a" * 64, detail="synthetic")
            self.assertEqual((result["action"], result["receipt"]), (action, "a" * 64))
            self.assertNotIn("detail", result)
        self.assertEqual(self.parse(0, "empty")["pending"], 0)
        refusal = self.parse(1, "rejected", reason="synthetic")
        self.assertNotIn("synthetic", str(refusal))
        self.assertIn("Correct", refusal["diagnostic"])

    def test_queue_is_unconfirmed_and_only_same_channel_can_reconcile(self) -> None:
        queued = self.parse(2, "queued", pending=2, retryAfter=60)
        self.assertEqual(queued, {"status": "queued", "channel": "research-cli", "pending": 2, "retryAfter": 60})
        # Simulate the operator's next result only. Never invoke a flush.
        receipt = {"action": "commented", "pending": 1, "receipt": "b" * 64}
        with self.assertRaises(feedback.FeedbackUnavailable):
            self.parse(0, "delivered", channel="other", **receipt)
        self.assertEqual(self.parse(0, "delivered", channel=queued["channel"], **receipt)["pending"], 1)

    def test_wrong_exit_codes_and_bad_fields_fail_closed(self) -> None:
        for code, status, fields in (
            (0, "queued", {"pending": 1, "retryAfter": 5}), (2, "queued", {"pending": 1, "retryAfter": -1}),
            (2, "queued", {"pending": True, "retryAfter": 5}), (0, "empty", {"pending": 1}),
            (0, "rejected", {}), (1, "error", {}), (0, "delivered", {"action": "opened", "receipt": "https://example.invalid"}),
        ):
            with self.subTest(status=status), self.assertRaises(feedback.FeedbackUnavailable):
                self.parse(code, status, **fields)


class NoImplicitReportsTests(unittest.TestCase):
    def test_feedback_as_a_search_term_keeps_help_and_parse_errors(self) -> None:
        query = ["--timeout", "1", "brave", "search", "feedback"]
        for tail, code in ((["--help"], 0), (["--count", "invalid"], 2)):
            update = Mock()
            with self.subTest(tail=tail), redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main([*query, *tail], environ={}, spawn_update=update), code)
                self.assertNotIn("sensitive feedback", err.getvalue())
                update.assert_called_once()

    def test_skip_cases_preserve_research_exit_codes_and_never_call_feedback(self) -> None:
        success = HttpResponse(200, {}, b'{"results":[{"title":"Example"}]}')
        failure = HttpResponse(503, {}, b"temporary")
        query = ["bgpt", "search", "feedback"]
        for case, argv, responses, codes in (
            ("routine authentication", ["brave", "search", "query"], [], [2]),
            ("setup", ["help", "keys"], [], [0]),
            ("one-off mistake", ["bgpt", "typo"], [], [2]),
            ("transient error and recovery", query, [failure, success], [1, 0]),
            ("duplicate without new evidence", query, [failure, failure], [1, 1]),
            ("uneventful success", ["--timeout", "1", *query], [success], [0]),
        ):
            with self.subTest(case=case), patch.object(feedback, "preview") as preview, redirect_stderr(io.StringIO()):
                send = Mock(side_effect=responses)
                for code in codes:
                    self.assertEqual(cli.main(argv, environ={}, transport=send, stdout=io.StringIO(),
                                              stderr=io.StringIO(), spawn_update=Mock()), code)
                preview.assert_not_called()
