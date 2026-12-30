"""One fixed Python entry point per job. Credentials travel only through stdin."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from research_cli.http import HttpRequest, HttpResponse, Transport
from research_cli.providers import bgpt, brave, exa, firecrawl, reddit, tgstat, x

_ORIGINS = {
    "bgpt": {bgpt.DEFAULT_ORIGIN},
    "brave": {brave.DEFAULT_ORIGIN},
    "exa": {exa.DEFAULT_ORIGIN},
    "firecrawl": {firecrawl.DEFAULT_ORIGIN},
    "reddit": {reddit.DEFAULT_ORIGIN, reddit.TOKEN_ORIGIN},
    "telegram": {tgstat.DEFAULT_ORIGIN},
    "x": {x.DEFAULT_ORIGIN, x.ASSET_ORIGIN, x.FXTWITTER_ORIGIN},
}
_JSON_LIMIT = 8 * 1024 * 1024
_FILE_LIMIT = 25 * 1024 * 1024


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        fp.close()
        raise ValueError("provider redirected the request")

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def provider_transport(provider: str, timeout: float) -> Transport:
    """Only the adapter's own HTTPS origins; no ambient proxy or credential redirects."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def send(request: HttpRequest) -> HttpResponse:
        parts = urlsplit(request.url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in _ORIGINS[provider] or request.method not in {"GET", "POST"}:
            raise ValueError("unexpected provider origin or method")
        headers = dict(request.headers)
        if origin in {x.ASSET_ORIGIN, x.FXTWITTER_ORIGIN}:
            headers = {k: v for k, v in headers.items() if k.lower() in {"accept", "user-agent", "referer"}}
        req = urllib.request.Request(request.url, request.body, headers, method=request.method)
        try:
            response = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as error:
            with error:
                return HttpResponse(error.code, {}, b"")
        with response:
            limit = _FILE_LIMIT if provider == "telegram" else _JSON_LIMIT
            data = response.read(limit + 1)
            if len(data) > limit or not 200 <= response.status < 300:
                raise ValueError("invalid provider response")
            return HttpResponse(response.status, dict(response.headers.items()), data)

    return send


def run_provider(argv: list[str], environ: dict[str, str], directory: Path, remaining: float) -> dict:
    """Kill and reap blocked adapters, including non-HTTP ones, at the overall deadline."""
    with tempfile.TemporaryDirectory(prefix="research-home-") as home:
        env = {
            "HOME": home, "TMPDIR": home, "XDG_CACHE_HOME": home, "XDG_CONFIG_HOME": home,
            "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
        }
        try:
            child = subprocess.run(
                [sys.executable, "-B", "-s", "-P", "-m", "research_cli.hosted.worker"],
                input=json.dumps([argv, environ, str(directory.resolve())]).encode("utf-8"),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd=home,
                timeout=remaining, check=True,
            )
            return json.loads(child.stdout)
        except subprocess.TimeoutExpired:
            return {"error": {"code": "timed_out", "message": "Research job exceeded its deadline."}}
        except (OSError, ValueError, RecursionError, subprocess.CalledProcessError):
            return {"error": {"code": "provider_error", "message": "Research worker failed."}}


def _main() -> None:
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_FSIZE, (_FILE_LIMIT, _FILE_LIMIT))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    from .dispatch import execute, validate

    argv, environ, directory = json.load(sys.stdin.buffer)
    args = validate(argv)
    transport = provider_transport(args.provider, args.timeout)
    outcome = execute(argv, environ, Path(directory), transport=transport)
    data = json.dumps(outcome, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if len(data) > _JSON_LIMIT - 1024:
        data = b'{"error":{"code":"too_large","message":"Reduce the requested result count."}}'
    sys.stdout.buffer.write(data)


if __name__ == "__main__":
    _main()
