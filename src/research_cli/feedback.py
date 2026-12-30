"""Local previews only. No provider configuration, delivery key, or outbox."""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

from research_cli import __version__

CHANNEL = "research-cli"
CLIENT_VERSION = "0.1.0"
KINDS = {
    "bug": "challenge",
    "failure": "failure",
    "instructions": "challenge",
    "blocked": "challenge",
    "workaround": "note",
}


class InvalidFeedback(Exception):
    """The caller must supply a sanitized summary. Never echo the input."""


class FeedbackUnavailable(Exception):
    """Do not retry or report success for an uncertain outcome."""


# The client validates again, but the child's argv is already visible at that
# point. Accept short prose, not pasted documents or credential-shaped text.
_UNSAFE = re.compile(
    r"@|://|www\.|-----BEGIN|```|diff --git|Traceback \(|(?:^|\s)(?:system|user|assistant|prompt):"
    r"|\bbearer\s+\S"
    # Login arguments embedded in prose, including both --flag value and --flag=value.
    r"|--(?:password|api-(?:id|hash|key)|token|secret|phone(?:-code-hash)?|code|session|cookie)[\s:=]"
    # Provider, cookie and environment assignments, even with quoted field names.
    r"|(?:password|passwd|passphrase|secret|token|api[-_ ]?(?:key|id|hash)|authorization|cookie"
    r"|client[-_]id|ct0|tgstat_(?:idrk?|sirk|csrk|settings)|session(?:_file)?"
    r"|phone(?:[-_]code[-_]hash)?|feedback[-_]key[\w-]*)[\"']?\s*[:=]"
    r"|gh[pousr]_|github_pat_|xox[abposr]-|\b[srp]k[-_][\w-]{10,}|(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[\w-]{30,}"
    r"|(?:rpt1|sfk1)_|\beyJ[\w-]+\.eyJ|\b[\da-f]{32,}\b|(?:\d[ ().-]?){10,}",
    re.IGNORECASE,
)


def _summary(text: str, *, title: bool = False) -> str:
    low, high = (3, 120) if title else (1, 20_000)
    if not isinstance(text, str) or not text.isprintable() or not low <= len(text.strip()) <= high:
        raise InvalidFeedback
    if _UNSAFE.search(text):
        raise InvalidFeedback
    # Allow ordinary phrases like "Basic usage" but not a Basic auth pair.
    for token in re.findall(r"\bbasic +([a-z0-9+/]+=*)", text, re.IGNORECASE | re.ASCII):
        try:
            if b":" in base64.b64decode(token + "==="):
                raise InvalidFeedback
        except binascii.Error:
            continue
    return text.strip()


def _run(arguments: list[str]) -> subprocess.CompletedProcess[bytes]:
    if sys.platform not in ("linux", "darwin"):
        raise FeedbackUnavailable
    import fcntl

    home = Path.home()
    if not home.is_absolute() or os.pathsep in str(home):
        raise FeedbackUnavailable
    installation = home / ".local/share/research-cli/feedback"
    prefix = installation / CLIENT_VERSION
    client = prefix / "node_modules/.bin/feedback"
    # Neither PATH, Node options, a profile nor secrets come from the caller.
    env = {
        "HOME": str(home),
        "PATH": str(prefix / "bin"),
        "FEEDBACK_PROFILE": json.dumps({
            "agent": "research-cli-agent",
            "project": CHANNEL,
            "default": CHANNEL,
            "channels": [{"name": CHANNEL, "version": __version__}],
        }),
    }
    # Lock the installation across CLI processes and versions. Fail closed if
    # busy; do not write a lock file, enqueue a report or schedule a retry.
    lock = os.open(installation, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return subprocess.run(
            [str(client), "report", "--dry-run", *arguments],
            shell=False,
            cwd=prefix,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=100,  # The client has a 90-second deadline.
            check=False,
        )
    finally:
        os.close(lock)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise FeedbackUnavailable
    return result


def _invalid_constant(_: str) -> NoReturn:
    # Python's JSON decoder also accepts NaN and infinities by default.
    raise FeedbackUnavailable


def _result(code: int, output: bytes, kind: str) -> dict[str, Any]:
    """Check the 0.1.0 result contract. Do not copy arbitrary client fields."""
    try:
        data = json.loads(output.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise FeedbackUnavailable from None
    if not isinstance(data, dict) or data.get("channel") != CHANNEL:
        raise FeedbackUnavailable
    status = data.get("status")
    safe = {"status": status, "channel": CHANNEL}
    if (code, status) == (0, "preview"):
        if data != {**safe, "version": __version__, "kind": kind}:
            raise FeedbackUnavailable
        return safe

    # A future authorized runner may see these outcomes. A preview must not.
    pending = data.get("pending")
    if type(pending) is not int or not 0 <= pending <= 25:
        raise FeedbackUnavailable
    safe["pending"] = pending
    if (code, status) == (0, "empty") and pending == 0:
        return safe
    if (code, status) == (0, "delivered"):
        action, receipt = data.get("action"), data.get("receipt")
        if (
            action in ("opened", "commented", "accepted")
            and isinstance(receipt, str)
            and re.fullmatch(r"[0-9a-f]{64}", receipt)
        ):
            return {**safe, "action": action, "receipt": receipt}
    if (code, status) == (2, "queued") and pending:
        delay = data.get("retryAfter")
        if type(delay) is int and delay >= 0:
            return {**safe, "retryAfter": delay}
    if (code, status) == (1, "rejected"):
        return {**safe, "diagnostic": "Correct the refusal before resubmitting."}
    raise FeedbackUnavailable


def preview(
    *,
    channel: str,
    category: str,
    title: str,
    actual: str,
    expected: str | None = None,
    tried: str | None = None,
) -> dict[str, Any]:
    if channel != CHANNEL or category not in KINDS:
        raise InvalidFeedback
    args = [f"--channel={channel}", f"--type={category}", f"--title={_summary(title, title=True)}"]
    if expected is not None:
        args.append(f"--expected={_summary(expected)}")
    elif category != "workaround":
        raise InvalidFeedback
    args.append(f"--actual={_summary(actual)}")
    if tried is not None:
        args.append(f"--tried={_summary(tried)}")
    try:
        child = _run(args)
    except (OSError, RuntimeError, subprocess.SubprocessError):
        raise FeedbackUnavailable from None
    result = _result(child.returncode, child.stdout, KINDS[category])
    if result["status"] != "preview":
        raise FeedbackUnavailable
    return result
