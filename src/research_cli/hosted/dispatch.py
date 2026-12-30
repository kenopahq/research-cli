"""Run the research-only subset of the native CLI inside a private job worker."""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import re
import secrets
import stat
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import parse_qs, unquote, urlsplit

from research_cli import cli
from research_cli.errors import MissingKeyError, ProviderHttpError
from research_cli.http import HttpRequest, HttpResponse, Transport
from research_cli.keys import require_telegram_app, require_tgstat_session
from research_cli.providers import reddit, telegram, tgstat, x


COMMANDS: dict[str, tuple[str, ...]] = {
    "bgpt": ("search",),
    "brave": ("search", "llm-context"),
    "exa": ("search", "contents"),
    "firecrawl": ("search", "scrape", "papers"),
    "reddit": ("search", "thread", "subreddit"),
    "x": ("search", "thread"),
    "telegram": ("search", "sources", "mentions", "export", "catalogs", "get", "download"),
}

# The native parser still enforces the flags for each leaf. New CLI options must
# be explicitly reviewed before they can cross the hosted boundary.
_FLAGS = frozenset("""
    --timeout --num-results --days-back --output-format --count --country
    --freshness --offset --include-domains --exclude-domains --category
    --start-published --end-published --highlights --text --formats --live
    --max-age --no-main-content --limit --categories --scrape --k --authors
    --from --to --question --intent --mode --anchors --sort --time --subreddit
    --depth --product --cursor --compact --fields --peer-type --start --end
    --language --minus-words --views-range --channel-id --source-sort --forwards
    --hide-forwards --hide-deleted --strong --extended --only-mentioned
    --download --media --jobs --group --chat
""".split())
_KEYS = {
    "bgpt": ("BGPT_API_KEY",),
    "brave": ("BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY"),
    "exa": ("EXA_API_KEY",),
    "firecrawl": ("FIRECRAWL_API_KEY",),
    "reddit": ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"),
    "x": ("X_AUTH_TOKEN", "X_CT0"),
    "telegram": (
        "TGSTAT_IDR", "TGSTAT_IDRK", "TGSTAT_SIRK", "TGSTAT_CSRK", "TGSTAT_SETTINGS",
        "TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_SESSION",
    ),
}
_SECRET = re.compile(
    r"\bbearer\s+\S|://[^/\s?#]*@|-----BEGIN .*PRIVATE KEY"
    r"|(?:password|passwd|secret|token|api[-_ ]?(?:key|id|hash)|authorization|cookie|client[-_]id"
    r"|ct0|tgstat_(?:idrk?|sirk|csrk|settings)|session(?:_file)?|phone(?:[-_]code[-_]hash)?)"
    r"[\"']?\s*[:=]|--(?:password|secret|token|cookie|session|api-(?:key|hash|id))\s"
    r"|\b(?:github_pat_|gh[pousr]_|sk[-_][\w-]{10,}|eyJ[\w-]+\.eyJ)", re.I,
)
_INVALID = "invalid hosted research request"


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs.update(add_help=False, allow_abbrev=False)
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> NoReturn:
        raise ValueError(_INVALID) from None

    def exit(self, status=0, message=None) -> NoReturn:
        raise ValueError(_INVALID)


@cache
def _parser() -> argparse.ArgumentParser:
    return cli.build_parser(parser_class=_Parser)


def _sensitive(text: str) -> bool:
    text = unquote(text)
    if _SECRET.search(text):
        return True
    # A query like "basic research" is not a Basic authentication header.
    for token in re.findall(r"\bbasic\s+([a-z0-9+/]+=*)", text, re.I | re.ASCII):
        try:
            if b":" in base64.b64decode(token + "==="):
                return True
        except binascii.Error:
            continue
    return False


def _check_target(args: argparse.Namespace) -> None:
    if hasattr(args, "url"):
        url = urlsplit(args.url)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
            raise ValueError(_INVALID)
    if hasattr(args, "paper_id") and {".", ".."}.intersection(unquote(args.paper_id).split("/")):
        raise ValueError(_INVALID)
    if args.provider == "x" and args.operation == "thread":
        x.parse_tweet_ref(args.target)
    if args.provider == "reddit":
        if args.operation == "thread" and not reddit.parse_thread_ref(args.target).isalnum():
            raise ValueError(_INVALID)
        sub = args.name if args.operation == "subreddit" else getattr(args, "subreddit", None)
        if sub and not re.fullmatch(r"[a-zA-Z0-9_+]+", reddit.normalize_subreddit(sub) or ""):
            raise ValueError(_INVALID)
    if args.provider == "telegram" and hasattr(args, "start"):
        tgstat._dot_date(args.start)
        tgstat._dot_date(args.end)
    if args.provider == "telegram" and args.operation in {"get", "download"}:
        if args.chat:
            chat = telegram.parse_target(args.chat)
            if chat["kind"] != "username" or not args.target.isdecimal():
                raise ValueError(_INVALID)
            args.target = f"https://t.me/{chat['username']}/{args.target}"
            args.chat = None
        target = telegram.parse_target(args.target)
        if (target["kind"] != "message" or target["username"].isdecimal()
                or not 0 < target["message_id"] < 2**31):
            raise ValueError(_INVALID)


def validate(argv: list[str]) -> argparse.Namespace:
    """Reject unsafe argv without printing help, exiting, or echoing inputs."""
    if not isinstance(argv, list) or not 2 <= len(argv) <= 128:
        raise ValueError(_INVALID)
    seen = set()
    for i, token in enumerate(argv):
        if (not isinstance(token, str) or not token.strip() or len(token) > 8192
                or not token.isprintable() or _sensitive(token)):
            raise ValueError(_INVALID)
        if token.startswith("-"):
            flag = token.partition("=")[0]
            if flag not in _FLAGS or flag in seen:
                raise ValueError(_INVALID)
            if flag == "--download" and argv[i:i + 2] != ["--download", "@files"]:
                raise ValueError(_INVALID)
            seen.add(flag)
    args = _parser().parse_args(argv)
    if getattr(args, "operation", None) not in COMMANDS.get(args.provider, ()):
        raise ValueError(_INVALID)
    if args.operation == "papers" and args.papers_op not in {"search", "inspect", "read", "related"}:
        raise ValueError(_INVALID)
    args.timeout = getattr(args, "timeout", 60.0)
    if not 0 < args.timeout <= 120:
        raise ValueError(_INVALID)
    bounds = {
        "limit": (1, tgstat.MAX_POSTS if args.provider == "telegram" else 100),
        "num_results": (1, 100), "count": (1, 100), "k": (1, 100), "depth": (1, 100),
        "offset": (0, tgstat.MAX_POSTS - tgstat.PAGE_SIZE), "jobs": (1, 8),
        "days_back": (1, 36500), "max_age": (0, 365 * 86400 * 1000),
    }
    for name, (low, high) in bounds.items():
        value = getattr(args, name, None)
        if value is not None and not low <= value <= high:
            raise ValueError(_INVALID)
    try:
        _check_target(args)
    except (ValueError, OSError, OverflowError, ProviderHttpError):
        raise ValueError(_INVALID) from None
    return args


def _check_name(name: str) -> None:
    if (not name or name.startswith((".", "-")) or name.endswith(".") or name != name.strip()
            or not name.isprintable() or len(name.encode()) > 180 or re.search(r'[<>:"/\\|?*]', name)
            or re.fullmatch(r"CON|CONIN\$|CONOUT\$|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]",
                            name.partition(".")[0].rstrip(), re.I)):
        raise ValueError("unsafe artifact name")


class _MediaBuffer:
    """Telethon accepts a write-only stream. Do not give it a filesystem path."""

    def __init__(self, job: _Job):
        self.job = job
        self.data = bytearray()

    def write(self, chunk: bytes) -> int:
        self.job.consume(len(chunk))
        self.data.extend(chunk)
        return len(chunk)


class _Job:
    def __init__(self, directory: Path, keys: Mapping[str, str], transport: Transport | None):
        self.directory = directory.resolve(strict=True)
        if directory.is_symlink() or any(self.directory.iterdir()):
            raise ValueError("expected a private empty directory")
        self.remaining = tgstat.DEFAULT_MAX_BYTES
        self.transport = transport
        self.hidden = {str(self.directory), *(v for v in keys.values() if v)}
        self.files: dict[str, str] = {}

    def consume(self, size: int) -> None:
        if size > self.remaining:
            raise ValueError("artifact budget exceeded")
        self.remaining -= size

    def check_content(self, data: bytes | bytearray, *, encoded: bool = False) -> None:
        for value in self.hidden:
            text = json.dumps(value, ensure_ascii=False)[1:-1] if encoded else value
            # Short values (e.g. numeric app IDs) also occur inside unrelated
            # numbers and binary files. Compare those only as whole values.
            if len(text) < 6:
                found = f'"{text}"'.encode() in data if encoded else text.encode() == data
            else:
                found = text.encode() in data
            if found:
                raise ValueError("sensitive response")

    def send(self, request: HttpRequest) -> HttpResponse:
        # Never fall back to the CLI's unrestricted default transport.
        if self.transport is None:
            raise ValueError("missing hosted transport")
        auth = request.headers.get("Authorization")
        if auth:
            self.hidden.add(auth.split()[-1])
        if request.url.startswith(tgstat.DEFAULT_ORIGIN + "/") and request.body:
            self.hidden.update(parse_qs(request.body.decode()).get("_tgstat_csrk", []))
        response = self.transport(request)
        if request.url == tgstat.DEFAULT_ORIGIN + tgstat.EXPORT_PATH:
            # Inspect the raw name before the adapter strips path components or
            # writes the body. The job directory belongs only to this worker.
            headers = {k.lower(): v for k, v in response.headers.items()}
            content_type = headers.get("content-type", "").lower()
            if (not 200 <= response.status < 300 or content_type.startswith(("text/", "application/json"))
                    or response.body.lstrip().startswith((b"<", b"{", b"["))):
                raise ValueError("invalid export")
            match = tgstat._FILENAME_RE.search(headers.get("content-disposition", ""))
            if match:
                _check_name(unquote(match.group(1).strip().strip('"')))
            filename = tgstat._export_filename(headers)
            _check_name(filename)
            self.check_content(filename.encode())
            self.consume(len(response.body))
            self.check_content(response.body)
            if self.directory.is_symlink() or any(self.directory.iterdir()):
                raise ValueError("invalid export directory")
        return response

    async def download(self, client: Any, msg: Any, media: dict, filename: str) -> Path:
        _check_name(filename)
        self.check_content(filename.encode())
        if media.get("name", filename) != filename or not 0 <= media.get("size", 0) <= self.remaining:
            raise ValueError("invalid media metadata")
        buffer = _MediaBuffer(self)
        await client.download_media(msg, file=buffer)
        if not buffer.data or self.directory.is_symlink():
            raise ValueError("invalid download")
        self.check_content(buffer.data)
        path = self.directory / filename
        with path.open("xb") as output:
            output.write(buffer.data)
        return path

    def register(self, record: dict) -> None:
        path = Path(record["path"])
        _check_name(path.name)
        if path.parent != self.directory or path.name in self.files.values():
            raise ValueError("unexpected artifact path")
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != record["size"]:
            raise ValueError("invalid artifact")
        file_id = secrets.token_hex(16)
        self.files[file_id] = path.name
        record["path"] = {"file_id": file_id, "name": path.name, "size": info.st_size}

    def finish(self, args: argparse.Namespace, result: dict) -> dict:
        partial = False
        # Only native file-producing fields can grant file access. Scraped JSON
        # can contain arbitrary keys, including "path", "error" and "download".
        if args.provider == "telegram":
            if args.operation in {"export", "download"}:
                self.register(result)
            if args.operation == "search":
                partial = result["truncated"]
                if partial and not result["results"]:
                    raise ProviderHttpError("tgstat", 0, "search unavailable")
                for hit in result["results"]:
                    tg = hit.get("telegram", {})
                    if tg.get("error"):
                        tg["error"] = "telegram request failed"
                        partial = True
                    if tg.get("skipped"):
                        partial = True
                    if "download" in tg:
                        self.register(tg["download"])
                    hit.get("telegram_message", {}).get("from", {}).pop("phone", None)
            result.get("message", {}).get("from", {}).pop("phone", None)
        self.check_content(json.dumps(result, ensure_ascii=False, allow_nan=False).encode(), encoded=True)
        return {"result": result, "partial": partial, "files": self.files}


def execute(argv: list[str], environ: Mapping[str, str], directory: Path, *,
            transport: Transport | None = None) -> dict:
    """Execute in process. Only this worker's supplied provider keys are usable."""
    try:
        args = validate(argv)
    except ValueError:
        return {"error": {"code": "bad_request", "message": _INVALID}}
    backend = args.provider
    if backend == "telegram" and args.operation not in {"get", "download"}:
        backend = "tgstat"
    try:
        keys = {key: environ[key].strip() for key in _KEYS[args.provider] if environ.get(key)}
        if any(value in unquote(arg) for value in keys.values() if len(value) >= 6 for arg in argv):
            return {"error": {"code": "bad_request", "message": _INVALID}}
        enrich = getattr(args, "download", None) or getattr(args, "media", None)
        if enrich:
            require_tgstat_session(keys)
        if backend == "telegram" or enrich:
            require_telegram_app(keys)
            # The native missing-session fallback computes a config path. Never
            # enter it, including during Telegram enrichment of TGStat hits.
            if not keys.get("TELEGRAM_SESSION"):
                raise MissingKeyError("telegram", ("TELEGRAM_SESSION",))
        job = _Job(directory, keys, transport)
        keys["RESEARCH_CLI_NO_ENV_FILE"] = "1"
        if args.operation in {"export", "download"}:
            args.output = str(job.directory)
        if getattr(args, "download", None):
            args.download = str(job.directory)
        policy = telegram.MessagePolicy(public_only=True, download=job.download)
        token = telegram.message_policy.set(policy)
        try:
            result = cli._dispatch(args, keys, job.send)
        finally:
            telegram.message_policy.reset(token)
        return job.finish(args, result)
    except (MissingKeyError, ProviderHttpError) as exc:
        if exc.provider in {"tgstat", "telegram"}:
            backend = exc.provider
        if isinstance(exc, MissingKeyError):
            return {"error": {"code": "missing_key", "message": f"{backend} credentials unavailable"}}
    except Exception:
        # Neither transport exceptions nor upstream bodies are safe to echo.
        pass
    return {"error": {"code": "provider_error", "message": f"{backend} request failed"}}
