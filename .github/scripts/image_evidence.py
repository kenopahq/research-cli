"""Bind the tested Docker Hub digest to the Checks run and the live main ref."""

from __future__ import annotations

import http.client
import json
import os
import re
import sys
from pathlib import Path

COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
CHECKS_PATH = ".github/workflows/checks.yml"


class EvidenceError(Exception):
    pass


def require(condition: object, message: str) -> None:
    if not condition:
        raise EvidenceError(message)


def env_id(name: str) -> int:
    value = os.environ[name]
    require(re.fullmatch(r"[1-9][0-9]*", value), f"Invalid {name}")
    return int(value)


def event_id(value: object) -> int:
    # JSON booleans and floating-point numbers can compare equal to integer IDs.
    if type(value) is not int or value < 1:
        raise EvidenceError("Invalid event ID or attempt")
    return value


def checks_run(source: str, source_id: int, sha: str) -> dict[str, int]:
    # Bind the actual trigger, not a later run found by SHA or workflow name.
    require(
        os.environ["GITHUB_EVENT_NAME"] == "workflow_run" and os.environ["GITHUB_REF"] == "refs/heads/main"
        and os.environ["RESEARCH_HOSTED_ENABLED"] == "true",
        "Expected an enabled main workflow_run",
    )
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    run = event["workflow_run"]
    workflow = event.get("workflow", {})
    require(isinstance(run, dict) and isinstance(workflow, dict), "Invalid workflow metadata")
    # Require the event and head repositories. Check duplicate metadata wherever supplied.
    for repo in (event["repository"], run.get("repository", event["repository"]), run["head_repository"]):
        require(
            repo["full_name"] == source and event_id(repo["id"]) == source_id,
            "Unexpected source repository",
        )
    for key, expected in (("name", "Checks"), ("path", CHECKS_PATH)):
        values = [obj[key] for obj in (workflow, run) if key in obj]
        require(values and all(value == expected for value in values), f"Missing or wrong workflow {key}")
    require(
        event["action"] == run["status"] == "completed" and run["conclusion"] == "success"
        and run["event"] == "push" and run["head_branch"] == "main"
        and run["head_sha"] == sha and event_id(run["workflow_id"]) == env_id("RESEARCH_CHECKS_ID")
        and ("id" not in workflow or event_id(workflow["id"]) == run["workflow_id"]),
        "Expected successful Checks for this main push",
    )
    return {
        "workflow_id": run["workflow_id"],
        "run_id": event_id(run["id"]),
        "attempt": event_id(run["run_attempt"]),
    }


def verify_main(source: str, sha: str) -> None:
    token = os.environ["GH_TOKEN"]
    require(re.fullmatch(r"[!-~]+", token), "Missing or invalid GitHub token")
    # Connect directly to one HTTPS host. Never follow redirects or event URLs.
    connection = http.client.HTTPSConnection("api.github.com", timeout=10)
    try:
        connection.request("GET", f"/repos/{source}/git/ref/heads/main", headers={
            "User-Agent": "research-cli-image-evidence",
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
        })
        response = connection.getresponse()
        require(response.status == 200, "GitHub main ref lookup failed")
        ref = json.loads(response.read())
    finally:
        connection.close()
    require(
        ref["ref"] == "refs/heads/main" and ref["object"]["type"] == "commit" and ref["object"]["sha"] == sha,
        "Checked commit is no longer main",
    )


def main(args: list[str]) -> int:
    try:
        write = len(args) == 2 and args[0] == "write"
        require(write or args == ["check"], "Usage: image_evidence.py check | write PATH")
        source = os.environ["GITHUB_REPOSITORY"]
        source_id = env_id("GITHUB_REPOSITORY_ID")
        sha = os.environ["SHA"]
        image = os.environ["IMAGE"]
        require(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", source)
            and source.split("/")[1] not in {".", ".."},
            "Invalid repository",
        )
        require(
            re.fullmatch(r"[0-9a-f]{40}", sha) and sha == os.environ["GITHUB_SHA"],
            "Invalid or mismatched commit SHA",
        )
        require(
            len(image) <= 255 and re.fullmatch(rf"docker\.io/{COMPONENT}/{COMPONENT}", image),
            "Expected an untagged Docker Hub image",
        )
        if write:
            digest = os.environ["DIGEST"]
            require(re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Invalid image digest")

        checks = checks_run(source, source_id, sha)
        run_id = env_id("GITHUB_RUN_ID")
        require(run_id != checks["run_id"], "Checks and Image must be distinct runs")
        evidence = {
            "schema": 1,
            "kind": "image-evidence",
            "source": source,
            "source_repo_id": source_id,
            "commit": sha,
            "run_id": run_id,
            "attempt": env_id("GITHUB_RUN_ATTEMPT"),
            "checks": checks,
        }
        verify_main(source, sha)
        if write:
            evidence["images"] = {image: digest}
            Path(args[1]).write_text(json.dumps(evidence) + "\n", encoding="utf-8")
        return 0
    except EvidenceError as exc:
        print(f"image evidence: {exc}", file=sys.stderr)
    except (KeyError, TypeError, ValueError, OSError, http.client.HTTPException):
        # Do not echo untrusted input, request headers or transport errors.
        print("image evidence: invalid inputs or unavailable GitHub ref", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
