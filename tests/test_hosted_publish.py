"""Offline contract tests. Neither GitHub nor a Docker daemon is needed."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".github/scripts"
WORKFLOWS = ROOT / ".github/workflows"
PIN = "f0d0308bd2cc9a274520a29e9cafc0e05caa98ea"
IMAGE = "docker.io/example/research-api"
DIGEST = "sha256:" + "b" * 64
SHA = "a" * 40


def shell_step(workflow: str, step: str) -> str:
    # Execute shipped Bash rather than a second implementation of its guards.
    text = (WORKFLOWS / workflow).read_text().split(f"- id: {step}\n", 1)[1]
    return textwrap.dedent(text.split("run: |\n", 1)[1].split("\n      - ", 1)[0].split("\n\n  ", 1)[0])


class WorkflowTests(unittest.TestCase):
    def test_pilot_cannot_activate_future_publication(self) -> None:
        pilot = (WORKFLOWS / "hosted-pilot.yml").read_text()
        self.assertIn("on:\n  push:\n    branches: [feat/hosted-research-api]\n", pilot)
        self.assertIn("permissions:\n  contents: read\n", pilot)
        self.assertIn("runs-on: ubuntu-24.04", pilot)
        self.assertIn("persist-credentials: false", pilot)
        self.assertIn("python3 scripts/smoke-hosted.py", pilot)
        self.assertIn("retention-days: 7", pilot)
        for forbidden in ("secrets.", ": write", "docker push", "--push", "self-hosted", "workflow_dispatch:"):
            self.assertNotIn(forbidden, pilot)

    def test_inactive_reusable_templates(self) -> None:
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

    def test_every_main_push_runs_checks_but_only_enrolled_image_can_publish(self) -> None:
        checks = (WORKFLOWS / "checks.yml").read_text()
        image = (WORKFLOWS / "image.yml").read_text()
        for workflow in (checks, image):
            self.assertIn("branches: [main]", workflow)
            self.assertIn("contents: read", workflow)
            self.assertNotRegex(workflow, r"self-hosted|pipelines/|: write|pull_request|workflow_dispatch|:latest")
            self.assertNotRegex(workflow, r"head_commit\.message|deploy\(hosted\)|git log")
            self.assertEqual(workflow.count("runs-on:"), workflow.count("runs-on: ubuntu-24.04"))
            self.assertEqual(workflow.count("actions/checkout@"), workflow.count("persist-credentials: false"))
        self.assertIn("name: Checks\n\non:\n  push:\n    branches: [main]\n\npermissions:", checks)
        self.assertIn("  checks:\n    if: github.event.head_commit.id == github.sha\n    runs-on:", checks)
        self.assertNotRegex(checks, r"vars\.|environment:|secrets\.|--push|docker login")
        self.assertIn("name: Image\n\non:\n  workflow_run:\n    workflows: [Checks]", image)
        self.assertIn("types: [completed]", image)
        self.assertIn("vars.RESEARCH_HOSTED_ENABLED == 'true' && github.ref == 'refs/heads/main'", image)
        self.assertNotIn("github.event.workflow_run.head_commit", image)
        for condition in ("event == 'push'", "head_branch == 'main'", "conclusion == 'success'",
                          "workflow_id == vars.RESEARCH_CHECKS_ID",
                          "head_repository.id == github.event.repository.id", "head_sha == github.sha"):
            self.assertIn("github.event.workflow_run." + condition, image)
        self.assertIn("RESEARCH_CHECKS_ID: ${{ vars.RESEARCH_CHECKS_ID }}", image)
        self.assertIn("CONFIGURED_IMAGE: ${{ vars.RESEARCH_API_IMAGE }}", image)
        self.assertIn("\n  IMAGE: docker.io/dublok/research-cli\n", image)

    def test_checks_uploads_the_tested_client_separately_from_image_evidence(self) -> None:
        checks = (WORKFLOWS / "checks.yml").read_text()
        image = (WORKFLOWS / "image.yml").read_text()
        self.assertEqual(checks.count("actions/upload-artifact@"), 1)
        self.assertNotIn("image-evidence", checks)
        self.assertNotIn("research-cli-v1", image)
        offset = 0
        for fragment in (
            "docker build --no-cache --file Dockerfile.checks .",
            "python3 -I -S scripts/bundle-hosted.py dist/research-cli-v1.tar.gz",
            "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
            "name: research-cli-v1-${{ github.sha }}", "path: dist/research-cli-v1.tar.gz",
            "if-no-files-found: error", "retention-days: 7",
        ):
            offset = checks.index(fragment, offset) + len(fragment)

    def test_publish_requires_the_approved_repo_image_and_successful_checks_attempt(self) -> None:
        image = (WORKFLOWS / "image.yml").read_text()
        self.assertIn("  publish:\n    needs: validate\n    environment: research-image", image)
        self.assertIn("CHECKS_RUN_ID: ${{ github.event.workflow_run.id }}", image)
        self.assertIn("CHECKS_ATTEMPT: ${{ github.event.workflow_run.run_attempt }}", image)
        self.assertIn('select(.name == "checks") | .conclusion', image)
        script = shell_step("image.yml", "validate")
        stubs = r'''
python3() { return "$EVIDENCE_STATUS"; }
gh() {
    [[ $1 == api && $2 == repos/kenopahq/research-cli/actions/runs/820/attempts/2/jobs ]] || return 2
    printf '%s\n' "$JOB_RESULT"
    return "${API_STATUS:-0}"
}
'''
        approved = "docker.io/dublok/research-cli"
        env = {"PATH": os.devnull, "GITHUB_REPOSITORY": "kenopahq/research-cli", "GITHUB_REPOSITORY_ID": "1348607650",
               "IMAGE": approved, "CONFIGURED_IMAGE": approved, "CHECKS_RUN_ID": "820", "CHECKS_ATTEMPT": "2",
               "EVIDENCE_STATUS": "0", "JOB_RESULT": "success"}
        for overrides in (
            {}, {"GITHUB_REPOSITORY_ID": "1348607651"}, {"GITHUB_REPOSITORY_ID": "01348607650"},
            {"CONFIGURED_IMAGE": ""}, {"CONFIGURED_IMAGE": "docker.io/dublok/another"},
            {"CONFIGURED_IMAGE": approved.upper()}, {"CONFIGURED_IMAGE": approved + ":latest"},
            {"EVIDENCE_STATUS": "1"}, {"API_STATUS": "1"}, {"JOB_RESULT": "skipped"}, {"JOB_RESULT": "failure"},
            {"JOB_RESULT": "cancelled"}, {"JOB_RESULT": ""}, {"JOB_RESULT": "success\nsuccess"},
        ):
            with self.subTest(overrides=overrides):
                run = subprocess.run(
                    ["/bin/bash", "-c", stubs + script], env=env | overrides,
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(run.returncode == 0, not overrides, run.stderr)

    def test_native_release_is_manual_only_and_main_only(self) -> None:
        release = (WORKFLOWS / "release.yml").read_text()
        self.assertEqual(release.split("\non:\n")[1].split("\n\n")[0], "  workflow_dispatch:")
        self.assertNotRegex(release, r"head_commit|deploy\(hosted\)|route:|always\(\)")
        self.assertIn("jobs:\n  test:\n    if: github.ref == 'refs/heads/main'", release)
        # Actions compares strings without case sensitivity. Check the exact ref before checkout.
        guard = release.split("- run: ", 1)[1].splitlines()[0]
        self.assertLess(release.index(guard), release.index("actions/checkout@"))
        for ref in ("refs/heads/main", "refs/heads/Main", "refs/tags/main", "refs/heads/topic"):
            with self.subTest(ref=ref):
                run = subprocess.run(["/bin/bash", "-c", guard], env={"PATH": os.devnull, "GITHUB_REF": ref}, timeout=5)
                self.assertEqual(run.returncode == 0, ref == "refs/heads/main")
        for job, needs in (("version", "test"), ("zipapp", "version"), ("freeze", "version"),
                           ("publish", "version, zipapp, freeze")):
            self.assertIn(f"  {job}:\n    needs: [{needs}]", release)
        for fragment in ("unittest discover -s tests -v", "python scripts/semver.py next", 'git tag "$tag"',
                         "research-cli-pyz", "research-cli-Darwin-arm64", "research-cli-Linux-x86_64",
                         "research-cli-Linux-aarch64", "research-cli-Windows-x86_64.exe", "--verify-tag"):
            self.assertIn(fragment, release)

    def test_publication_is_scoped_and_digest_smoke_precedes_evidence(self) -> None:
        image = (WORKFLOWS / "image.yml").read_text()
        self.assertEqual(image.count("environment:"), 1)
        self.assertEqual(image.count("secrets."), 2)
        self.assertNotRegex(image, r"RESEARCH_DOCKERHUB_|inherit")
        registry = image.split("- id: registry\n", 1)[1].split("run: |", 1)[0]
        for key in ("DOCKERHUB_USERNAME", "DOCKERHUB_TOKEN"):
            self.assertIn(key + ": ${{ secrets." + key + " }}", registry)
        self.assertEqual(image.count("actions/upload-artifact@"), 1)
        self.assertEqual(image.count("docker push"), 1)
        self.assertEqual(image.count("docker build"), 1)
        offset = 0
        for fragment in (
            "image_evidence.py check", "environment: research-image", '--build-arg REVISION="$SHA"',
            'python3 -I -S scripts/smoke-hosted.py "$candidate"', 'docker tag "$candidate" "$IMAGE:$SHA"',
            "GH_TOKEN: ${{ github.token }}", "CONFIGURED_IMAGE: ${{ vars.RESEARCH_API_IMAGE }}",
            "python3 -I -S .github/scripts/image_evidence.py check", "- id: registry", "docker login",
            "--password-stdin", "unset DOCKERHUB_USERNAME DOCKERHUB_TOKEN", 'docker push "$IMAGE:$SHA"',
            'docker pull --platform linux/amd64 "$IMAGE@$digest"', "steps.registry.outputs.digest",
            '.github/scripts/test-image.sh --local "$IMAGE" "$DIGEST" "$SHA"',
            "image_evidence.py write", "actions/upload-artifact@",
            "name: image-evidence-v1-${{ github.run_id }}-${{ github.run_attempt }}",
            "image-evidence.json", "if-no-files-found: error", "retention-days: 90",
        ):
            offset = image.index(fragment, offset) + len(fragment)
        self.assertNotRegex(shell_step("image.yml", "registry"), r"scripts/|docker build|--secret|python|\bgh\b")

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


class PrivateRegistryTests(unittest.TestCase):
    summary = f"{SHA}: digest: {DIGEST} size: 1579"

    def publish(self, report: str, fail: str = "", **env: str) -> tuple[subprocess.CompletedProcess, list[str]]:
        # Only disposable file utilities exist on PATH. The shell function never calls Docker.
        stubs = r'''
docker() {
    [[ -d $DOCKER_CONFIG && $DOCKER_CONFIG == "$RUNNER_TEMP"/* ]] || return 8
    case $1 in
        login)
            echo login >> "$TRACE"
            [[ $* == 'login --username fixture --password-stdin' ]] || return 9
            read -r input
            [[ $input == offline-placeholder ]] || return 10
            echo simulated > "$DOCKER_CONFIG/config.json"
            ;;
        push|pull)
            [[ -f $DOCKER_CONFIG/config.json && ! -v DOCKERHUB_USERNAME && ! -v DOCKERHUB_TOKEN ]] || return 11
            echo "$*" >> "$TRACE"
            if [[ $1 == push ]]; then printf '%s\n' "$REPORT"; fi
            ;;
        logout) echo logout >> "$TRACE" ;;
        *) return 12 ;;
    esac
    if [[ $1 == "$FAIL" ]]; then echo offline-placeholder >&2; return 13; fi
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools, auth, output, trace = (root / name for name in ("bin", "runner", "output", "trace"))
            tools.mkdir()
            auth.mkdir()
            for name in ("mktemp", "rm", "rmdir"):
                (tools / name).symlink_to(shutil.which(name))
            result = subprocess.run(
                ["/bin/bash", "-c", stubs + shell_step("image.yml", "registry")],
                env={"PATH": str(tools), "RUNNER_TEMP": str(auth), "GITHUB_OUTPUT": str(output),
                     "DOCKERHUB_USERNAME": "fixture", "DOCKERHUB_TOKEN": "offline-placeholder",
                     "IMAGE": IMAGE, "SHA": SHA, "REPORT": report, "FAIL": fail, "TRACE": str(trace), **env},
                cwd=root, capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(list(auth.iterdir()), [])
            self.assertNotIn("offline-placeholder", result.stdout + result.stderr)
            if result.returncode:
                self.assertFalse(output.exists())
            else:
                self.assertEqual(output.read_text(), f"digest={DIGEST}\n")
            return result, trace.read_text().splitlines() if trace.exists() else []

    def test_authenticated_pull_is_bound_to_the_only_push_summary(self) -> None:
        result, calls = self.publish("12345: Layer already exists\n" + self.summary)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, ["login", f"push {IMAGE}:{SHA}", f"pull --platform linux/amd64 {IMAGE}@{DIGEST}", "logout"])

    def test_missing_registry_credentials_never_reach_login(self) -> None:
        for key in ("DOCKERHUB_USERNAME", "DOCKERHUB_TOKEN"):
            with self.subTest(key=key):
                result, calls = self.publish(self.summary, **{key: ""})
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(set(calls) <= {"logout"})

    def test_no_pull_or_output_for_missing_malformed_wrong_or_duplicate_digest(self) -> None:
        for report in ("", self.summary.replace(SHA, "d" * 40), self.summary.replace(DIGEST, DIGEST[:-1]),
                       self.summary.upper(), self.summary + " junk", self.summary + "\n" + self.summary):
            with self.subTest(report=report):
                result, calls = self.publish(report)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, ["login", f"push {IMAGE}:{SHA}", "logout"])

    def test_failure_after_login_push_or_pull_cleans_up_without_exposing_diagnostics(self) -> None:
        for failure in ("login", "push", "pull", "logout"):
            with self.subTest(failure=failure):
                result, calls = self.publish(self.summary, fail=failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls[-1], "logout")
                if failure != "logout":
                    self.assertEqual(calls[-2].split()[0], failure)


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
            "GITHUB_REF": "refs/heads/main", "RESEARCH_HOSTED_ENABLED": "true", "RESEARCH_CHECKS_ID": "71",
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

    def test_publish_only_retry_rechecks_current_enrollment_and_main_before_registry(self) -> None:
        # Rerunning publish need not rerun validate. Exercise the step immediately before registry alone.
        image = (WORKFLOWS / "image.yml").read_text()
        step = image.split("- id: registry\n", 1)[0].rsplit("\n      - ", 1)[1]
        self.assertNotRegex(step, r"continue-on-error|if:|secrets\.|docker ")
        script = textwrap.dedent(step.split("run: |\n", 1)[1])
        # Both the old gh query and the shipped evidence script see the same offline main tip.
        stubs = r'''
gh() { printf '%s\n' "$MAIN_SHA"; }
python3() {
    "$PYTHON" -I -S - "$3" "$4" <<'PY'
import os, runpy, sys
from unittest.mock import patch
with patch("http.client.HTTPSConnection") as https:
    response = https.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = os.environ["MAIN_REF"].encode()
    sys.exit(runpy.run_path(sys.argv[1])["main"](sys.argv[2:]))
PY
}
'''
        approved = "docker.io/dublok/research-cli"
        base = self.env | {"PATH": os.devnull, "PYTHON": sys.executable, "MAIN_SHA": SHA,
                           "GITHUB_REPOSITORY": "kenopahq/research-cli", "GITHUB_REPOSITORY_ID": "1348607650",
                           "IMAGE": approved, "CONFIGURED_IMAGE": approved}
        for overrides in (
            {}, {"RESEARCH_HOSTED_ENABLED": "false"}, {"CONFIGURED_IMAGE": ""}, {"CONFIGURED_IMAGE": IMAGE},
            {"GITHUB_REPOSITORY_ID": "1348607651"}, {"RESEARCH_CHECKS_ID": "72"}, {"MAIN_SHA": "c" * 40},
        ):
            with self.subTest(overrides=overrides):
                env = base | overrides
                # All repository IDs agree even for the wrong source, so only the exact pin can reject it.
                self.event["repository"].update(id=int(env["GITHUB_REPOSITORY_ID"]), full_name=env["GITHUB_REPOSITORY"])
                self.event_path.write_text(json.dumps(self.event))
                self.ref["object"]["sha"] = env["MAIN_SHA"]
                run = subprocess.run(
                    ["/bin/bash", "-c", stubs + script], cwd=ROOT, env=env | {"MAIN_REF": json.dumps(self.ref)},
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(run.returncode == 0, not overrides, run.stderr)

    def test_commit_messages_do_not_route_main_pushes(self) -> None:
        for message in ("fix: normal", "", "deploy(hosted): ready\n\nbody", "Deploy(hosted): mixed case",
                        "feat: normal\n\ndeploy(hosted): in body", "雪 '$(exit 1)' ${{ github.ref }}"):
            with self.subTest(message=message), patch.dict(self.event["workflow_run"], head_commit={"message": message}):
                self.invoke("check", valid=True)

    def test_workflow_identity_does_not_depend_on_optional_run_path(self) -> None:
        del self.event["workflow_run"]["path"]
        self.invoke("check", valid=True)
        with patch.dict(self.event["workflow"], path=".github/workflows/other.yml"):
            self.invoke("check", valid=False)
        with patch.dict(self.event["workflow"], id=88), patch.dict(self.event["workflow_run"], workflow_id=88):
            self.invoke("check", valid=False)

    def test_duplicated_run_metadata_is_not_required_but_identity_is(self) -> None:
        run = self.event["workflow_run"]
        del run["repository"], run["name"]
        self.invoke("check", valid=True)
        del self.event["workflow"]
        self.invoke("check", valid=False)
        run["name"] = "Checks"
        self.invoke("check", valid=True)
        del run["path"]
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
            ("status", "queued"), ("conclusion", "failure"), ("conclusion", "skipped"), ("conclusion", "cancelled"),
            ("name", "CI"), ("path", "other.yml"),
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
            ("GITHUB_REF", "refs/heads/other"), ("RESEARCH_HOSTED_ENABLED", ""), ("RESEARCH_HOSTED_ENABLED", "TRUE"),
            ("RESEARCH_CHECKS_ID", ""), ("RESEARCH_CHECKS_ID", "071"), ("RESEARCH_CHECKS_ID", "72"), ("IMAGE", ""),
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
    def run_script(self, *args: str, label: str = SHA, platform: str = "linux/amd64") -> subprocess.CompletedProcess:
        # No executables on PATH. Only the two recording shell functions can run.
        stubs = r'''
docker() {
    echo "docker $*" >&2
    if [[ $1 == image && $2 == inspect ]]; then
        if [[ $* == *'{{.Os}}/{{.Architecture}}'* ]]; then printf '%s ' "$PLATFORM"; fi
        echo "$LABEL"
    fi
}
python3() { echo "python3 $*" >&2; }
source "$0" "$@"
'''
        return subprocess.run(
            ["bash", "-c", stubs, SCRIPTS / "test-image.sh", *args],
            executable="/bin/bash", env={"PATH": os.devnull, "LABEL": json.dumps(label), "PLATFORM": platform},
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

    def test_local_digest_is_verified_and_smoked_without_a_second_pull(self) -> None:
        result = self.run_script("--local", IMAGE, DIGEST, SHA)
        self.assertEqual(result.returncode, 0, result.stderr)
        inspect, smoke = result.stderr.splitlines()
        self.assertTrue(inspect.startswith("docker image inspect "))
        self.assertTrue(inspect.endswith(f" {IMAGE}@{DIGEST}"))
        self.assertEqual(smoke, f"python3 scripts/smoke-hosted.py {IMAGE}@{DIGEST}")
        for invalid in ({"label": "c" * 40}, {"platform": "linux/arm64"}):
            wrong = self.run_script("--local", IMAGE, DIGEST, SHA, **invalid)
            self.assertEqual(wrong.returncode, 1)
            self.assertNotRegex(wrong.stderr, "docker pull|python3")

    def test_missing_or_wrong_revision_cannot_reach_smoke(self) -> None:
        for label in ("", "c" * 40, SHA + "\n"):
            result = self.run_script(IMAGE, DIGEST, SHA, label=label)
            self.assertEqual(result.returncode, 1)
            self.assertIn("docker image inspect", result.stderr)
            self.assertNotIn("python3", result.stderr)

    def test_invalid_references_never_reach_docker(self) -> None:
        for args in ((IMAGE + ":latest", DIGEST, SHA), (IMAGE, DIGEST[:-1], SHA), (IMAGE, DIGEST, ""), (),
                     ("--local", IMAGE, DIGEST[:-1], SHA), ("--other", IMAGE, DIGEST, SHA)):
            result = self.run_script(*args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("docker pull", result.stderr)
