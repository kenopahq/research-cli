#!/usr/bin/env -S python3 -I -S
"""Standalone Research API v1 client. Python 3.11+, standard library only."""

from __future__ import annotations

import http.client
import ipaddress
import json
import os
import re
import secrets
import sys
import threading
import unicodedata
from concurrent.futures import Future
from contextlib import ExitStack, contextmanager
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

COMMANDS = {
    "bgpt": ["search"],
    "brave": ["search", "llm-context"],
    "exa": ["search", "contents"],
    "firecrawl": ["search", "scrape", "papers"],
    "reddit": ["search", "thread", "subreddit"],
    "x": ["search", "thread"],
    "telegram": ["search", "sources", "mentions", "export", "catalogs", "get", "download"],
}
TOPICS = {
    "install": "Keep SKILL.md and research_cli.py together. Use Python 3.11+ and the absolute "
               "path to the sibling script: python3 -I -S /path/to/research_cli.py --help. "
               "Or install the executable as research-cli on PATH.",
    "keys": "RESEARCH_API_URL defaults to https://research.h1.niyz.com. With RESEARCH_API_TOKEN "
            "unset and RESEARCH_API_AUTH unset, the client uses Tailscale mode against that origin. "
            "For a custom Tailscale origin, set RESEARCH_API_URL and RESEARCH_API_AUTH=tailscale; "
            "for bearer access, set RESEARCH_API_TOKEN and leave RESEARCH_API_AUTH unset or bearer. "
            "Network-only access may use operator-managed "
            "provider credentials on the server; the client never sends provider keys. If the "
            "server has none, commands that need keys return missing_key. Never pass credentials "
            "as arguments.",
}
# Only exact, non-credential provider options may cross the boundary. The server
# still parses the original values and enforces each operation's own options.
SWITCHES = frozenset("""--highlights --text --live --no-main-content --scrape --compact
    --hide-forwards --hide-deleted --strong --extended --only-mentioned""".split())
OPTIONS = frozenset("""--timeout --num-results --days-back --output-format --count --country
    --freshness --offset --include-domains --exclude-domains --category --start-published
    --end-published --formats --max-age --limit --categories --k --authors --from --to
    --question --intent --mode --anchors --sort --time --subreddit --depth --product --cursor
    --fields --peer-type --start --end --language --minus-words --views-range --channel-id
    --source-sort --forwards --media --jobs --group --chat""".split())
MAX_JSON = 8 * 1024 * 1024
MAX_FILES = 25 * 1024 * 1024
WALL_SECONDS = 150
DEFAULT_ORIGIN = "https://research.h1.niyz.com"
ID = re.compile(r"[0-9a-f]{32}")


class Failure(Exception):
    def __init__(self, message="Incompatible Research API v1 response.", code=1):
        super().__init__(message)
        self.code = code


def usage(message="Unsupported or ambiguous arguments. Run research-cli --help."):
    raise Failure(message, 2)


def local(argv):
    if argv[:1] == ["feedback"]:
        usage("Feedback is not available through the hosted API; nothing was sent.")
    if argv[:2] == ["telegram", "login"] or argv[:1] == ["login"]:
        usage("Login is not available here. Ask the server operator to configure Telegram offline.")
    if argv == ["--version"]:
        return {"name": "research-cli", "api": "v1"}
    if not argv or argv == ["help"] or "-h" in argv or "--help" in argv:
        return {"usage": "research-cli PROVIDER OPERATION [ARGS] | capabilities | help TOPIC",
                "commands": COMMANDS, "topics": list(TOPICS)}
    if argv[:1] == ["help"]:
        if len(argv) != 2 or argv[1] not in TOPICS:
            usage()
        return {"provider": "help", "topic": argv[1], "body": TOPICS[argv[1]]}


def check_value(value, flag=None):
    text = value.strip()
    if not text or text.startswith(("-", "~", "@files")) or "\\" in value or any(ord(c) < 32 for c in value):
        usage()
    if text.lower().startswith(("https://", "http://")):
        try:
            target = urlsplit(text)
        except ValueError:
            usage()
        if not target.hostname or target.username is not None:
            usage()
        for key, _ in parse_qsl(target.query):
            if re.fullmatch(r"(?i)api[-_]?key|(?:access[-_]?)?token|password|session|secret|authorization", key):
                usage("Do not include credentials in a URL.")
        return
    if re.search(r"(?i)(?:^|[\s=@])(?:/|\.\.?/|~/|file:|[a-z]:/)", text):
        usage()
    # A relative filename can look like a bare provider argument. Keep known
    # public targets, paper identifiers, opaque cursors and ordinary query text.
    if ("/" in text and " " not in text and flag != "--cursor"
            and not re.match(r"(?i)^(?:t\.me|telegram\.me|joinchat|(?:doi:)?10\.\d+|arxiv:[\w.-]+)/", text)):
        usage()


def prepare(argv):
    if argv == ["capabilities"]:
        return argv, None
    if len(argv) < 2 or argv[1] not in COMMANDS.get(argv[0], ()):
        usage()
    command = argv[:2]
    wire = command.copy()
    args = iter(argv[2:])
    if command == ["firecrawl", "papers"]:
        op = next(args, None)
        if op not in ("search", "inspect", "read", "related"):
            usage()
        wire.append(op)
    single = argv[0] == "telegram" and argv[1] in ("export", "download")
    destination = None
    positional = 0
    for arg in args:
        if not arg.startswith("-"):
            check_value(arg)
            positional += 1
            wire.append(arg)
            continue
        flag, equal, value = arg.partition("=")
        if flag.startswith("-o") and flag != "-o":
            flag, equal, value = "-o", "=", arg[2:]
        if flag in SWITCHES and not equal:
            wire.append(arg)
            continue
        if not equal:
            value = next(args, "")
        if flag in ("--output", "-o", "--download"):
            if destination is not None or not value.strip() or value.startswith(("-", "@files")):
                usage()
            if flag == "--download" and command == ["telegram", "search"]:
                wire.extend(["--download", "@files"])
            elif flag == "--download" or not single:
                usage()
            destination = Path(value).expanduser()
            if ".." in destination.parts:
                usage("Use an unambiguous output path without '..'.")
        elif flag in OPTIONS:
            if flag == "--output-format" and command != ["bgpt", "search"]:
                usage()
            check_value(value, flag)
            wire.extend([arg] if equal else [arg, value])
        else:
            usage()
    if positional != (0 if command == ["telegram", "catalogs"] else 1):
        usage()
    if single and destination is None:
        destination = Path.cwd()
    return wire, destination


def origin(value):
    try:
        if not re.fullmatch(r"https?://(?:[a-zA-Z0-9.-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?/?", value):
            raise ValueError
        url = urlsplit(value)
        if not url.hostname or url.port == 0:
            raise ValueError
        if ":" not in url.hostname and not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in url.hostname.removesuffix(".").split(".")
        ):
            raise ValueError
        if url.scheme == "http" and not ipaddress.ip_address(url.hostname).is_loopback:
            raise ValueError
        return url
    except ValueError:
        usage("Set RESEARCH_API_URL to an HTTPS origin without a path. HTTP requires literal loopback.")


def remote_error(error):
    if not isinstance(error, dict) or not isinstance(error.get("message"), str):
        raise Failure()
    code = error.get("code")
    # Never echo an untrusted code, HTTP reason, response body or exception.
    if code in ("auth", "unauthorized", "forbidden"):
        usage("Authentication failed. Check your API access and RESEARCH_API_AUTH.")
    if code == "missing_key":
        backend = re.search(r"\b(tgstat|telegram|brave|exa|firecrawl|reddit|x|bgpt)\b", error["message"].lower())
        usage(f"Missing server credentials for {backend[0] if backend else 'this provider'} (missing_key).")
    if code in ("bad_request", "usage"):
        usage("The API rejected the arguments (bad_request). Check the command and flags.")
    if code == "busy":
        raise Failure("The Research API is busy. Try again later.")
    if code == "timed_out":
        raise Failure("The job timed out on the server. Try a narrower request.")
    raise Failure("Research API request failed.")


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise Failure()
    return result


class API:
    def __init__(self):
        self.url = origin(os.environ.get("RESEARCH_API_URL") or DEFAULT_ORIGIN)
        self.token = os.environ.get("RESEARCH_API_TOKEN")
        self.scope = None
        auth = os.environ.get("RESEARCH_API_AUTH")
        if auth is None:
            auth = "bearer" if self.token is not None else "tailscale"
        if auth == "tailscale":
            if self.url.scheme != "https" or self.token is not None:
                usage("Tailscale mode requires HTTPS and an unset RESEARCH_API_TOKEN.")
            self.scope = secrets.token_hex(32)
        elif auth != "bearer":
            usage("RESEARCH_API_AUTH must be bearer or tailscale.")
        elif not re.fullmatch(r"[A-Za-z0-9._~-]{32,256}", self.token or ""):
            usage("Set a valid RESEARCH_API_TOKEN in the environment.")

    def request(self, path, argv=None, size=None):
        # http.client connects directly. It does not consult proxies or follow redirects.
        secure = self.url.scheme == "https"
        connection = http.client.HTTPSConnection if secure else http.client.HTTPConnection
        conn = connection(self.url.hostname, self.url.port or (443 if secure else 80), timeout=20)
        headers = {"Authorization": "Bearer " + self.token} if self.token else {}
        if self.scope and path not in ("/healthz", "/v1/capabilities"):
            headers["X-Research-Scope"] = self.scope
        data = None
        if argv is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps({"argv": argv}).encode()
        try:
            conn.request("POST" if data else "GET", path, data, headers)
            with conn.getresponse() as response:
                status = response.status
                if 300 <= status < 400:
                    raise Failure("Research API redirect refused.")
                if status in (401, 403):
                    usage("Authentication failed. Check your API access and RESEARCH_API_AUTH.")
                if status < 400 and status != (202 if data else 200):
                    raise Failure()
                binary = size is not None and status == 200
                limit = size if binary else MAX_JSON
                body = response.read(limit + 1)
                length = response.getheader("Content-Length")
                if len(body) > limit or (length is not None and length != str(len(body))):
                    raise Failure("Oversized or incomplete Research API response.")
                if binary:
                    if len(body) != size:
                        raise Failure("Incomplete file. Nothing saved.")
                    return body
                if response.headers.get_content_type() != "application/json":
                    raise Failure()
        finally:
            conn.close()
        reply = json.loads(body.decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(reply, dict) or reply.get("api", "v1") != "v1":
            raise Failure()
        if status >= 400:
            remote_error(reply.get("error"))
        return reply

    def run(self, argv):
        if argv == ["capabilities"]:
            result = self.request("/v1/capabilities")
            commands = result.get("commands")
            deadline = result.get("deadline_seconds")
            if (result.get("api") != "v1" or type(deadline) is not int or not 0 < deadline <= 120
                    or not isinstance(commands, dict) or not all(
                        provider and isinstance(ops, list) and all(isinstance(op, str) and op for op in ops)
                        for provider, ops in commands.items())):
                raise Failure()
            return result, False
        job = self.request("/v1/jobs", argv)
        job_id = job.get("id")
        if not isinstance(job_id, str) or not ID.fullmatch(job_id):
            raise Failure()
        while job.get("id") == job_id:
            state = job.get("status")
            if state == "failed":
                remote_error(job.get("error"))
            if state == "succeeded":
                if ("error" in job or not isinstance(job.get("result"), dict)
                        or not isinstance(job.get("partial"), bool)):
                    raise Failure()
                return job["result"], job["partial"]
            if state not in ("queued", "running") or job.keys() & {"error", "result", "partial"}:
                raise Failure()
            job = self.request(f"/v1/jobs/{job_id}?wait=10")
        raise Failure()


def safe_name(name):
    return (isinstance(name, str) and name and name == name.strip() and not name.startswith((".", "-"))
            and not name.endswith(".") and len(name.encode()) <= 180
            and not any(c in '<>:"/\\|?*' or unicodedata.category(c).startswith("C") for c in name)
            and not re.fullmatch(r"(?i)CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]", name.split(".")[0].rstrip()))


def downloads(result, search):
    # Only the native file slots are actionable. Other provider data is inert.
    if not search:
        yield result
        return
    if not isinstance(result.get("results"), list):
        raise Failure()
    for hit in result["results"]:
        telegram = hit.get("telegram") if isinstance(hit, dict) else None
        if isinstance(telegram, dict) and "download" in telegram:
            yield telegram["download"]


def fetch(api, argv, destination):
    result, partial = api.run(argv)
    serialized = json.dumps(result, ensure_ascii=False, allow_nan=False)
    if any(secret and secret in serialized for secret in (api.token, api.scope)):
        raise Failure("Refusing an unsafe API response.")
    files = []
    if destination is not None:
        total = 0
        for item in downloads(result, argv[1] == "search"):
            ref = item.get("path") if isinstance(item, dict) else None
            if (not isinstance(ref, dict) or ref.keys() != {"file_id", "name", "size"}
                    or not isinstance(ref["file_id"], str) or not ID.fullmatch(ref["file_id"])
                    or not safe_name(ref["name"]) or type(ref["size"]) is not int or ref["size"] < 0):
                raise Failure("Invalid API file descriptor.")
            total += ref["size"]
            if total > MAX_FILES or len(files) >= 1000:
                raise Failure("Too many files or more than 25 MiB. Nothing saved.")
            files.append(item)
    blobs = []
    for item in files:
        ref = item["path"]
        blobs.append((item, api.request("/v1/files/" + ref["file_id"], size=ref["size"])))
    return result, partial, blobs


@contextmanager
def output_directory(path):
    # Walk from the filesystem root with directory FDs, never following symlinks.
    if not hasattr(os, "O_NOFOLLOW") or os.link not in os.supports_dir_fd:
        raise Failure("Saving files requires a filesystem with secure directory access and hard links.")
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                os.mkdir(part, mode=0o700, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def unlink_ours(fd, name, inode):
    try:
        if os.path.samestat(inode, os.stat(name, dir_fd=fd, follow_symlinks=False)):
            os.unlink(name, dir_fd=fd)
    except FileNotFoundError:
        pass


def save(destination, search, files):
    destination = destination.absolute()
    directory = destination if search or destination.is_dir() else destination.parent
    with output_directory(directory) as fd, ExitStack() as cleanup, ExitStack() as rollback:
        staged = []
        for item, body in files:
            name = item["path"]["name"] if directory == destination else destination.name
            if not safe_name(name):
                usage("Unsafe output filename.")
            tmp = ".research-" + secrets.token_hex(16)
            handle = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=fd)
            with os.fdopen(handle, "wb") as stream:
                inode = os.fstat(handle)
                cleanup.callback(unlink_ours, fd, tmp, inode)
                stream.write(body)
            staged.append((tmp, name, inode))
            item["path"] = str(directory / name)
        # link() atomically refuses existing files, including dangling symlinks.
        for tmp, name, inode in staged:
            os.link(tmp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            rollback.callback(unlink_ours, fd, name, inode)
        rollback.pop_all()


def execute(argv):
    reply = local(argv)
    if reply is not None:
        return reply
    wire, destination = prepare(argv)
    api = API()
    if api.token and (any(api.token in arg for arg in argv)
                      or (destination is not None and api.token in str(destination.absolute()))):
        usage("Credentials must not be passed as arguments.")
    # Socket timeouts alone cannot bound DNS or a slow drip of response bytes.
    # The worker does network I/O only; it can never publish files after timeout.
    future = Future()

    def transfer():
        try:
            future.set_result(fetch(api, wire, destination))
        except Exception as exc:
            future.set_exception(exc)

    threading.Thread(target=transfer, daemon=True).start()
    result, partial, files = future.result(timeout=WALL_SECONDS)
    if files:
        save(destination, wire[1] == "search", files)
    if partial:
        print("Warning: partial results; some items were unavailable.", file=sys.stderr)
    return result


def main():
    try:
        print(json.dumps(execute(sys.argv[1:]), allow_nan=False, separators=(",", ":")))
        return 0
    except Failure as exc:
        print(exc, file=sys.stderr)
        return exc.code
    except TimeoutError:
        print("Research API request timed out.", file=sys.stderr)
    except (OSError, http.client.HTTPException):
        print("Request or file save failed. Check connectivity, permissions, existing files and symlinks.", file=sys.stderr)
    except (ValueError, RuntimeError, OverflowError):
        print("Invalid arguments or incompatible Research API response.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
