"""Exercise the packaging contract and the smoke script without a Docker daemon."""

import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[1]
SMOKE = ROOT / "scripts" / "smoke-hosted.py"
JOB = "0123456789abcdef" * 2


class ImageTests(unittest.TestCase):
    def test_build_context_is_a_literal_allowlist(self):
        rules = (ROOT / ".dockerignore").read_text().splitlines()
        self.assertEqual(rules[0], "**")
        for rule in rules[1:]:
            self.assertRegex(rule, r"^!(?:README\.md|pyproject\.toml|src/research_cli/"
                             r"(?:(?:hosted|providers)/)?[a-z_]+\.py)$")
        for path in ("__init__", "cli", "providers/brave", "hosted/__main__", "hosted/export",
                      "hosted/config", "hosted/dispatch", "hosted/jobs", "hosted/server", "hosted/worker"):
            self.assertIn(f"!src/research_cli/{path}.py", rules)

    def test_non_root_runtime_uses_the_mounted_config(self):
        lines = (ROOT / "Dockerfile").read_text().splitlines()
        self.assertIn("USER 10001:10001", lines)
        self.assertEqual(json.loads(lines[-1].removeprefix("CMD ")), [
            "python", "-m", "research_cli.hosted", "--bind", "0.0.0.0", "--port", "8080",
            "--config", "/run/secrets/research_callers",
        ])

    def test_revision_is_on_the_runtime_image(self):
        runtime = (ROOT / "Dockerfile").read_text().rsplit("FROM ", 1)[1]
        self.assertIn("ARG REVISION=unknown", runtime)
        self.assertIn("LABEL org.opencontainers.image.revision=$REVISION", runtime)

    def test_compose_keeps_the_host_private(self):
        config = (ROOT / "compose.yaml").read_text()
        self.assertIn("${RESEARCH_CALLERS_FILE:?", config)
        self.assertIn("${RESEARCH_API_IMAGE:?", config)
        self.assertIn('ports: ["127.0.0.1:8787:8080"]', config)
        self.assertIn("read_only: true", config)
        self.assertIn("cap_drop: [ALL]", config)
        self.assertIn("no-new-privileges", config)
        self.assertIn("/tmp:rw,noexec,nosuid,nodev,size=", config)
        for key in ("cpus", "mem_limit", "pids_limit"):
            self.assertRegex(config, rf"(?m)^    {key}: [1-9]")
        self.assertIn("/healthz", config)
        self.assertNotRegex(config, r"(?m)^\s*(?:networks|network_mode|volumes|privileged|env_file|environment):")


class ProbeTests(unittest.TestCase):
    tailnet = [
        (200, {"ok": True}), (200, {"api": "v1"}), (401, {}), (202, {"id": JOB}),
        (200, {"status": "succeeded", "result": {"operation": "catalogs"}}), (404, {}),
    ]

    def setUp(self):
        self.probe = runpy.run_path(str(SMOKE))["probe"]
        self.connect = self.enterContext(patch("http.client.HTTPConnection"))
        self.conn = self.connect.return_value
        self.responses = [
            (200, {"ok": True}), (401, {}), (200, {"api": "v1"}), (202, {"id": JOB}),
            (200, {"status": "failed", "error": {"code": "missing_key"}}),
        ]

    def check(self, token="test-caller"):
        self.conn.getresponse.side_effect = [
            Mock(status=status, read=Mock(return_value=json.dumps(body).encode()))
            for status, body in self.responses
        ]
        self.probe(token)

    def test_checks_anonymous_and_authenticated_requests_and_waits_for_worker(self):
        self.check()
        for call in self.connect.call_args_list:
            self.assertEqual(call.args, ("127.0.0.1", 8080))
            self.assertGreater(call.kwargs["timeout"], 0)
        requests = self.conn.request.call_args_list
        self.assertEqual([call.args for call in requests], [
            ("GET", "/healthz"), ("GET", "/v1/capabilities"), ("GET", "/v1/capabilities"),
            ("POST", "/v1/jobs"), ("GET", f"/v1/jobs/{JOB}?wait=10"),
        ])
        for call in requests[:2]:
            self.assertNotIn("Authorization", call.kwargs["headers"])
        for call in requests[2:]:
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-caller")
        self.assertEqual(json.loads(requests[3].kwargs["body"]), {"argv": ["brave", "search", "fixture"]})

    def test_tailnet_needs_no_bearer_and_isolates_the_offline_job(self):
        self.responses = self.tailnet
        owner, other = "ab" * 32, "cd" * 32
        with patch("secrets.token_hex", side_effect=[owner, other]) as random:
            self.check(None)
        self.assertEqual(random.call_args_list, [call(32), call(32)])
        requests = self.conn.request.call_args_list
        self.assertEqual([r.args for r in requests], [
            ("GET", "/healthz"), ("GET", "/v1/capabilities"), ("POST", "/v1/jobs"),
            ("POST", "/v1/jobs"), ("GET", f"/v1/jobs/{JOB}?wait=10"), ("GET", f"/v1/jobs/{JOB}"),
        ])
        content = {"Content-Type": "application/json"}
        self.assertEqual([r.kwargs["headers"] for r in requests], [
            {}, {}, content, {**content, "X-Research-Scope": owner},
            {"X-Research-Scope": owner}, {"X-Research-Scope": other},
        ])
        for request in requests[2:4]:
            self.assertEqual(json.loads(request.kwargs["body"]), {"argv": ["telegram", "catalogs"]})

    def test_tailnet_fails_closed_without_printing_job_ids(self):
        for index, replacement in [
            (1, (401, {})), (2, (202, {"id": JOB})), (4, (200, {"status": "failed"})),
            (4, (200, {"status": "succeeded", "result": {}})), (5, (200, {})),
        ]:
            with self.subTest(index=index):
                self.responses = self.tailnet.copy()
                self.responses[index] = replacement
                with self.assertRaises(RuntimeError) as exc:
                    self.check(None)
                self.assertNotIn(JOB, str(exc.exception))

    def test_fails_closed_on_wrong_status_payload_or_job_id(self):
        for index, replacement in [
            (0, (200, {"ok": False})), (1, (200, {})), (2, (200, {"api": "v2"})),
            (3, (202, {"id": "../other"})), (4, (200, {"status": "running"})),
            (4, (200, {"status": "failed", "error": {"code": "internal"}})),
        ]:
            with self.subTest(index=index, replacement=replacement):
                previous = self.responses[index]
                self.responses[index] = replacement
                with self.assertRaises(RuntimeError):
                    self.check()
                self.responses[index] = previous

    def test_startup_has_a_deadline(self):
        self.conn.request.side_effect = ConnectionRefusedError
        with patch("time.monotonic", side_effect=[0, 100]), patch("time.sleep"):
            with self.assertRaises(RuntimeError):
                self.check()


class SmokeTests(unittest.TestCase):
    def exercise(self, *, failure=None, fail_tailnet=False):
        config = None
        token = None
        commands = []
        creates = []
        image = "image@sha256:" + "cd" * 32

        def docker(args, **kwargs):
            nonlocal config, token
            commands.append(args)
            self.assertEqual(args[0], "docker")
            self.assertTrue(kwargs["check"])
            self.assertTrue(kwargs["capture_output"])
            self.assertLessEqual(kwargs["timeout"], 90)
            env = kwargs["env"]
            self.assertNotEqual(env["DOCKER_CONFIG"], os.environ["DOCKER_CONFIG"])
            self.assertNotIn("DOCKER_CONTEXT", env)
            self.assertNotIn("DOCKER_AUTH_CONFIG", env)
            self.assertNotIn("BRAVE_API_KEY", env)
            self.assertEqual(env["DOCKER_HOST"], "unix:///nonexistent.sock")
            if args[1] == "create":
                creates.append(args)
            tailnet = len(creates) == 2
            cid = ("ef" if tailnet else "ab") * 32
            fail = tailnet == fail_tailnet and args[1] == failure
            if args[1] == "create":
                self.assertIn("--network=none", args)
                self.assertIn("--pull=never", args)
                self.assertIn("--read-only", args)
                if tailnet:
                    self.assertNotIn("--mount", args)
                    self.assertEqual(args[args.index(image):], [
                        image, "python", "-m", "research_cli.hosted", "--bind", "0.0.0.0", "--port", "8080", "--tailnet",
                    ])
                    first = creates[0]
                    label = first.index("--label") + 1
                    self.assertNotEqual(first[label], args[label])
                    self.assertEqual(args[:label], first[:label])
                    self.assertEqual(args[label + 1:args.index(image)], first[label + 1:first.index("--mount")])
                else:
                    self.assertEqual(args[-1], image)
                    mount = args[args.index("--mount") + 1]
                    self.assertIn("dst=/run/secrets/research_callers,readonly", mount)
                    config = Path(mount.split("src=")[1].split(",")[0])
                    self.assertEqual(config.parent.stat().st_mode & 0o077, 0)
                    self.assertTrue(config.stat().st_mode & 0o004)
                if fail:
                    raise subprocess.TimeoutExpired(args, kwargs["timeout"])
                return subprocess.CompletedProcess(args, 0, stdout=cid + "\n")
            if args[1] == "ps":
                create = creates[-1]
                label = create[create.index("--label") + 1]
                self.assertRegex(label, r"^research-smoke=[0-9a-f]{32}$")
                self.assertEqual(args[args.index("--filter") + 1], "label=" + label)
                return subprocess.CompletedProcess(args, 0, stdout=cid + "\n")
            self.assertIn(cid, args)
            if args[1] == "exec" and tailnet:
                self.assertEqual(args[2:], [cid, "python", "-c", SMOKE.read_text(), "--probe-tailnet"])
                self.assertIsNone(kwargs["input"])
            elif args[1] == "exec":
                self.assertEqual(args[2:], ["-i", cid, "python", "-c", SMOKE.read_text(), "--probe"])
                token = kwargs["input"]
                self.assertGreaterEqual(len(token), 32)
                self.assertNotIn(token, repr(commands) + repr(env))
                self.assertEqual(json.loads(config.read_text()), {"callers": [{
                    "id": "demo", "token_sha256": hashlib.sha256(token.encode()).hexdigest(), "providers": {},
                }]})
            if fail:
                raise subprocess.CalledProcessError(1, args, stderr=token)

        with (
            patch.dict(os.environ, DOCKER_CONFIG="unrelated", DOCKER_CONTEXT="other", DOCKER_AUTH_CONFIG="unused",
                       DOCKER_HOST="unix:///nonexistent.sock", BRAVE_API_KEY="unused"),
            patch.object(sys, "argv", [str(SMOKE), image]),
            patch("subprocess.run", side_effect=docker),
            patch("sys.stdout", new_callable=io.StringIO) as out,
            patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            if failure:
                with self.assertRaises(SystemExit) as exc:
                    runpy.run_path(str(SMOKE), run_name="__main__")
                self.assertNotEqual(exc.exception.code, 0)
                if token:
                    self.assertNotIn(token, str(exc.exception))
            else:
                runpy.run_path(str(SMOKE), run_name="__main__")
            if token:
                self.assertNotIn(token, out.getvalue() + err.getvalue())
        cycle = ["create", "start", "exec", "rm"]
        expected = {
            "create": ["create", "ps", "rm"],
            "start": ["create", "start", "rm"],
        }.get(failure, cycle)
        if not failure or fail_tailnet:
            expected = cycle + expected
        self.assertEqual([cmd[1] for cmd in commands], expected)
        for cmd in commands:
            if cmd[1] == "rm":
                self.assertIn("--force", cmd)
        self.assertFalse(config.parent.exists())

    def test_private_resources_are_disposed_after_success(self):
        self.exercise()

    def test_private_resources_are_disposed_after_probe_failure(self):
        self.exercise(failure="exec")

    def test_private_resources_are_disposed_after_start_failure(self):
        self.exercise(failure="start")

    def test_timed_out_create_uses_only_its_unique_label_for_cleanup(self):
        self.exercise(failure="create")

    def test_tailnet_cleanup_also_covers_timeouts_and_failures(self):
        for action in ("create", "start", "exec"):
            with self.subTest(action=action):
                self.exercise(failure=action, fail_tailnet=True)
