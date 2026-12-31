"""Check a local image's default and tailnet modes without network or vendor keys."""

import hashlib
import http.client
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def probe(token: str | None) -> None:
    """Run inside the isolated container. Never follow redirects or use proxies."""

    def request(path, *, auth=None, expected=200, body=None, timeout=3):
        headers = dict(auth or {})
        if body is not None:
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=timeout)
        try:
            conn.request("GET" if body is None else "POST", path, body=body, headers=headers)
            response = conn.getresponse()
            if response.status != expected:
                raise RuntimeError(f"expected HTTP {expected}")
            if expected in (401, 404):
                return
            data = json.loads(response.read())
            if not isinstance(data, dict):
                raise RuntimeError("expected a JSON object")
            return data
        finally:
            conn.close()

    deadline = time.monotonic() + 15
    while True:
        try:
            health = request("/healthz", timeout=1)
            break
        except (ConnectionError, TimeoutError):
            if time.monotonic() >= deadline:
                raise RuntimeError("startup timed out") from None
            time.sleep(0.2)
    if len(health) != 1 or health.get("ok") is not True:
        raise RuntimeError("invalid health response")
    auth = {}
    if token is not None:
        request("/v1/capabilities", expected=401)
        auth = {"Authorization": f"Bearer {token}"}
    if request("/v1/capabilities", auth=auth).get("api") != "v1":
        raise RuntimeError("wrong API version")
    if token is None:
        body = json.dumps({"argv": ["telegram", "catalogs"]})
        request("/v1/jobs", expected=401, body=body)
        auth = {"X-Research-Scope": secrets.token_hex(32)}
    else:
        body = json.dumps({"argv": ["brave", "search", "fixture"]})
    job = request("/v1/jobs", auth=auth, expected=202, body=body).get("id")
    if not isinstance(job, str) or not re.fullmatch("[0-9a-f]{32}", job):
        raise RuntimeError("invalid job id")
    result = request(f"/v1/jobs/{job}?wait=10", auth=auth, timeout=13)
    if token is None:
        payload = result.get("result")
        if (result.get("status") != "succeeded" or not isinstance(payload, dict)
                or payload.get("operation") != "catalogs"):
            raise RuntimeError("expected offline Telegram catalogs")
        request(f"/v1/jobs/{job}", auth={"X-Research-Scope": secrets.token_hex(32)}, expected=404)
        return
    error = result.get("error")
    if result.get("status") != "failed" or not isinstance(error, dict) or error.get("code") != "missing_key":
        raise RuntimeError("expected the keyless worker to report missing_key")


def smoke(image: str, root: Path) -> None:
    env = {"HOME": str(root), "DOCKER_CONFIG": str(root), "PATH": os.environ.get("PATH", os.defpath)}
    if host := os.environ.get("DOCKER_HOST"):
        if not host.startswith("unix:///"):
            raise SystemExit("The smoke test requires a local Docker socket")
        env["DOCKER_HOST"] = host

    def docker(action, *args, stdin=None):
        try:
            return subprocess.run(
                ["docker", action, *args], env=env, input=stdin, text=True,
                capture_output=True, check=True, timeout=60 if action == "exec" else 30,
            )
        except (subprocess.SubprocessError, OSError):
            # Docker diagnostics and the image's output are not trusted to omit secrets.
            raise SystemExit(f"Hosted smoke failed during docker {action}") from None

    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    config = root / "callers.json"
    config.write_text(json.dumps({"callers": [{"id": "demo", "token_sha256": digest, "providers": {}}]}))
    # The enclosing directory is private. The bind-mounted digest must be readable by UID 10001.
    config.chmod(0o444)
    mount = f"type=bind,src={config},dst=/run/secrets/research_callers,readonly"
    run_container(docker, "--mount", mount, image, token=token)
    run_container(docker, image, "python", "-m", "research_cli.hosted",
                  "--bind", "0.0.0.0", "--port", "8080", "--tailnet")


def run_container(docker, *args, token=None):
    label = f"research-smoke={secrets.token_hex(16)}"
    cid = ""
    try:
        cid = docker(
            "create", "--pull=never", "--network=none", "--label", label,
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory=1g", "--cpus=2", "--pids-limit=128",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=512m,mode=1777",
            *args,
        ).stdout.strip()
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise SystemExit("Docker did not return a container ID")
        docker("start", cid)
        # Generate scopes inside the container. Only the bearer probe needs stdin.
        code = Path(__file__).read_text()
        if token is None:
            docker("exec", cid, "python", "-c", code, "--probe-tailnet")
        else:
            docker("exec", "-i", cid, "python", "-c", code, "--probe", stdin=token)
    finally:
        # A timed-out create may have reached the daemon before the client received its ID.
        if not re.fullmatch("[0-9a-f]{64}", cid):
            cid = docker("ps", "--all", "--quiet", "--no-trunc", "--filter", f"label={label}").stdout.strip()
        if cid:
            if not re.fullmatch("[0-9a-f]{64}", cid):
                raise SystemExit("Cannot identify a unique smoke container for cleanup")
            docker("rm", "--force", cid)


if __name__ == "__main__":
    if sys.argv == ["-c", "--probe"]:
        probe(sys.stdin.read())
    elif sys.argv == ["-c", "--probe-tailnet"]:
        probe(None)
    else:
        if len(sys.argv) != 2 or not sys.argv[1] or sys.argv[1].startswith("-"):
            raise SystemExit("usage: python scripts/smoke-hosted.py IMAGE")
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            with tempfile.TemporaryDirectory(prefix="research-smoke-") as temp:
                smoke(sys.argv[1], Path(temp).resolve())
        finally:
            signal.signal(signal.SIGTERM, previous)
        print("Hosted smoke passed: bearer and tailnet modes, isolated jobs and keyless workers")
