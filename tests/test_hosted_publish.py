"""Offline contract tests. Neither GitHub nor a Docker daemon is needed."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".github/scripts"
PIN = "f0d0308bd2cc9a274520a29e9cafc0e05caa98ea"
IMAGE = "docker.io/example/research-api"
DIGEST = "sha256:" + "b" * 64
SHA = "a" * 40


class WorkflowTests(unittest.TestCase):
    def test_pilot_cannot_activate_future_publication(self) -> None:
        active = ROOT / ".github/workflows"
        for name in ("checks.yml", "image.yml"):
            self.assertFalse((active / name).exists())
        pilot = (active / "hosted-pilot.yml").read_text()
        self.assertIn("on:\n  push:\n    branches: [feat/hosted-research-api]\n", pilot)
        self.assertIn("permissions:\n  contents: read\n", pilot)
        self.assertIn("runs-on: ubuntu-24.04", pilot)
        self.assertIn("persist-credentials: false", pilot)
        self.assertIn("python3 scripts/smoke-hosted.py", pilot)
        self.assertIn("retention-days: 7", pilot)
        for forbidden in ("secrets.", ": write", "docker push", "--push", "self-hosted", "workflow_dispatch:"):
            self.assertNotIn(forbidden, pilot)

    def test_only_opted_in_reusable_jobs(self) -> None:
        for name, reusable in (("Checks", "docker-ci"), ("Image", "docker-tested-push")):
            text = (ROOT / f".github/hosted-workflows/{name.lower()}.yml").read_text()
            self.assertIn(f"name: {name}\n", text)
            self.assertIn("permissions:\n  contents: read\n", text)
            self.assertNotIn(": write", text)
            self.assertIn("vars.RESEARCH_HOSTED_ENABLED == 'true'", text)
            self.assertIn(f"uses: kenopahq/pipelines/.github/workflows/{reusable}.yml@{PIN}", text)
            self.assertIn('runner_labels: \'["self-hosted","Linux","X64","docker"]\'', text)
            self.assertIn("branches: [main]", text)
            self.assertNotIn("inherit", text)
            if name == "Checks":
                self.assertIn("on:\n  push:", text)
                self.assertIn("dockerfile: Dockerfile.checks", text)
                self.assertNotIn("secrets:", text)
            else:
                self.assertIn("on:\n  workflow_run:", text)
                self.assertIn("workflows: [Checks]", text)
                self.assertIn("types: [completed]", text)
                for condition in (
                    "event == 'push'", "head_branch == 'main'", "conclusion == 'success'",
                    "head_repository.id == github.event.repository.id",
                ):
                    self.assertIn(f"github.event.workflow_run.{condition}", text)
                self.assertIn("checks_workflow_id: ${{ fromJSON(vars.RESEARCH_CHECKS_ID) }}", text)
                self.assertIn("image: ${{ vars.RESEARCH_API_IMAGE }}", text)
                self.assertIn("test_script: .github/scripts/test-image.sh", text)
                self.assertEqual(text.count("secrets."), 2)
                for key in ("DOCKERHUB_USERNAME", "DOCKERHUB_TOKEN"):
                    self.assertIn(key + ": ${{ secrets." + key + " }}", text)

    def test_checks_run_in_final_stage_with_narrow_context(self) -> None:
        modules = ["test_hosted_" + name for name in ("api", "e2e", "dispatch", "export", "jobs", "client")]
        dockerfile = (ROOT / "Dockerfile.checks").read_text().replace("\\\n", " ")
        stage = dockerfile.rsplit("FROM ", 1)[-1]
        self.assertTrue(stage.startswith("python:3.12"))
        self.assertIn("COPY --chmod=0755 skills/research-api/research_cli.py skills/research-api/", stage)
        self.assertIn("COPY --chmod=0755 scripts/probe-hosted.py scripts/bundle-hosted.py scripts/", stage)
        self.assertIn("PYTHONPATH=src:tests", stage)
        run = stage.rsplit("\nRUN ", 1)[-1].splitlines()[0].split()
        self.assertIn("unittest", run)
        self.assertEqual([arg for arg in run if arg.startswith("test_")], modules)
        patterns = (ROOT / "Dockerfile.checks.dockerignore").read_text().splitlines()
        self.assertEqual(patterns[0], "**")
        self.assertEqual(set(patterns[1:]), {
            "!pyproject.toml", "!README.md", "!src/research_cli/*.py", "!src/research_cli/providers/*.py",
            "!src/research_cli/hosted/*.py", "!skills/research-api/SKILL.md",
            "!skills/research-api/research_cli.py", "!tests/fixtures.py",
            "!tests/test_telegram.py", "!tests/test_tgstat.py",
            "!scripts/probe-hosted.py", "!scripts/bundle-hosted.py",
            *(f"!tests/{module}.py" for module in modules),
        })


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        spec = importlib.util.spec_from_file_location("image_evidence", SCRIPTS / "image_evidence.py")
        cls.script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.script)

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.event_path = Path(tmp.name) / "event.json"
        self.output = Path(tmp.name) / "evidence.json"
        self.env = {
            "GITHUB_EVENT_NAME": "workflow_run", "GITHUB_EVENT_PATH": str(self.event_path),
            "GITHUB_REPOSITORY": "example/source", "GITHUB_REPOSITORY_ID": "42",
            "GITHUB_RUN_ID": "821", "GITHUB_RUN_ATTEMPT": "3", "GITHUB_SHA": SHA,
            "GH_TOKEN": "offline-placeholder", "IMAGE": IMAGE, "SHA": SHA,
        }
        repo = {"id": 42, "full_name": "example/source"}
        workflow = {"id": 71, "name": "Checks", "path": ".github/workflows/checks.yml"}
        self.event = {
            "action": "completed", "repository": repo, "workflow": workflow,
            "workflow_run": {
                **workflow, "workflow_id": 71, "id": 820, "run_attempt": 2, "event": "push",
                "status": "completed", "conclusion": "success", "head_sha": SHA,
                "head_branch": "main", "repository": repo, "head_repository": repo,
            },
        }
        self.ref = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SHA}}
        self.https = self.enterContext(patch("http.client.HTTPSConnection"))
        self.connection = self.https.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200

    def invoke(self, mode: str, *, valid: bool, **overrides: str) -> None:
        self.event_path.write_text(json.dumps(self.event))
        self.response.read.return_value = json.dumps(self.ref).encode()
        env = self.env | ({"DIGEST": DIGEST} if mode == "write" else {}) | overrides
        args = [mode, str(self.output)] if mode == "write" else [mode]
        stderr = io.StringIO()
        with patch.dict(os.environ, env, clear=True), redirect_stderr(stderr):
            code = self.script.main(args)
        self.assertNotIn(self.env["GH_TOKEN"], stderr.getvalue())
        self.assertEqual(code == 0, valid, stderr.getvalue())
        self.assertEqual(self.output.exists(), valid and mode == "write")

    def test_both_modes_authenticate_main_and_emit_only_kcd_fields(self) -> None:
        for mode in ("check", "write"):
            self.invoke(mode, valid=True, GITHUB_API_URL="https://untrusted.invalid")
            self.assertEqual(self.https.call_args.args[0], "api.github.com")
            request = self.connection.request.call_args
            self.assertEqual(request.args, ("GET", "/repos/example/source/git/ref/heads/main"))
            self.assertEqual(request.kwargs["headers"]["Authorization"], "Bearer " + self.env["GH_TOKEN"])
        self.assertEqual(self.connection.request.call_count, 2)
        self.assertEqual(json.loads(self.output.read_text()), {
            "schema": 1, "kind": "image-evidence", "source": "example/source", "source_repo_id": 42,
            "commit": SHA, "run_id": 821, "attempt": 3,
            "checks": {"workflow_id": 71, "run_id": 820, "attempt": 2}, "images": {IMAGE: DIGEST},
        })

    def test_main_must_still_match_after_the_push(self) -> None:
        self.invoke("check", valid=True)
        self.ref["object"]["sha"] = "c" * 40
        self.invoke("write", valid=False)
        self.invoke("check", valid=False)

    def test_only_a_main_commit_ref_is_accepted(self) -> None:
        for ref in (
            None, {}, {"ref": "refs/tags/main", "object": self.ref["object"]},
            {"ref": "refs/heads/main", "object": {"type": "tag", "sha": SHA}},
        ):
            with self.subTest(ref=ref):
                self.ref = ref
                self.invoke("write", valid=False)

    def test_api_redirects_and_errors_fail_closed(self) -> None:
        for status in (301, 302, 307, 401, 404, 500):
            self.response.status = status
            self.response.getheader.return_value = "https://untrusted.invalid"
            self.connection.request.reset_mock()
            self.invoke("write", valid=False)
            self.connection.request.assert_called_once()
        self.connection.getresponse.side_effect = TimeoutError(self.env["GH_TOKEN"])
        self.invoke("check", valid=False)

    def test_reject_other_triggers_repos_and_malformed_ids(self) -> None:
        for field, value in (
            ("head_sha", "c" * 40), ("head_branch", "release"), ("event", "pull_request"),
            ("status", "queued"), ("conclusion", "failure"), ("name", "CI"), ("path", "other.yml"),
            ("workflow_id", 88), ("id", True), ("id", "820"), ("run_attempt", 0), ("run_attempt", 1.0),
            ("head_repository", {"id": 99, "full_name": "example/source"}),
            ("repository", {"id": 42, "full_name": "other/source"}), ("head_repository", None),
        ):
            with self.subTest(field=field, value=value), patch.dict(self.event["workflow_run"], {field: value}):
                for mode in ("check", "write"):
                    self.invoke(mode, valid=False)
        with patch.dict(self.event, action="requested"):
            self.invoke("write", valid=False)
        self.https.assert_not_called()

    def test_malformed_environment_is_not_evidence(self) -> None:
        for key, value in (
            ("GH_TOKEN", ""), ("GITHUB_EVENT_NAME", "push"), ("GITHUB_REPOSITORY", "example/.."),
            ("GITHUB_REPOSITORY_ID", "0"), ("GITHUB_RUN_ID", "-1"), ("GITHUB_RUN_ATTEMPT", "3.0"),
            ("GITHUB_SHA", "c" * 40),
            ("SHA", "a" * 39), ("IMAGE", IMAGE + ":latest"), ("IMAGE", IMAGE + "@" + DIGEST),
            ("IMAGE", "other.invalid/example/name"), ("IMAGE", "docker.io/example/../name"),
            ("DIGEST", ""), ("DIGEST", DIGEST.upper()), ("DIGEST", DIGEST[:-1]),
            ("GITHUB_RUN_ID", "820"),  # Checks and Image cannot be the same run.
        ):
            with self.subTest(key=key, value=value):
                self.invoke("write", valid=False, **{key: value})
                if key != "DIGEST":
                    self.invoke("check", valid=False, **{key: value})


class ImageSmokeTests(unittest.TestCase):
    def run_script(self, *args: str, label: str = SHA) -> subprocess.CompletedProcess:
        # No executables on PATH. Only the two recording shell functions can run.
        stubs = r'''
docker() {
    echo "docker $*" >&2
    if [[ $1 == image && $2 == inspect ]]; then echo "$LABEL"; fi
}
python3() { echo "python3 $*" >&2; }
source "$0" "$@"
'''
        return subprocess.run(
            ["bash", "-c", stubs, SCRIPTS / "test-image.sh", *args],
            executable="/bin/bash", env={"PATH": os.devnull, "LABEL": json.dumps(label)},
            capture_output=True, text=True, timeout=5,
        )

    def test_only_the_pulled_digest_is_inspected_and_smoked(self) -> None:
        result = self.run_script(IMAGE, DIGEST, SHA)
        self.assertEqual(result.returncode, 0, result.stderr)
        pull, inspect, smoke = result.stderr.splitlines()
        ref = f"{IMAGE}@{DIGEST}"
        self.assertEqual(pull, f"docker pull --platform linux/amd64 {ref}")
        self.assertTrue(inspect.startswith("docker image inspect "))
        self.assertIn('json (index .Config.Labels "org.opencontainers.image.revision")', inspect)
        self.assertTrue(inspect.endswith(" " + ref))
        self.assertEqual(smoke, f"python3 scripts/smoke-hosted.py {ref}")

    def test_missing_or_wrong_revision_cannot_reach_smoke(self) -> None:
        for label in ("", "c" * 40, SHA + "\n"):
            result = self.run_script(IMAGE, DIGEST, SHA, label=label)
            self.assertEqual(result.returncode, 1)
            self.assertIn("docker image inspect", result.stderr)
            self.assertNotIn("python3", result.stderr)

    def test_invalid_references_never_reach_docker(self) -> None:
        for args in ((IMAGE + ":latest", DIGEST, SHA), (IMAGE, DIGEST[:-1], SHA), (IMAGE, DIGEST, ""), ()):
            result = self.run_script(*args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("docker pull", result.stderr)
