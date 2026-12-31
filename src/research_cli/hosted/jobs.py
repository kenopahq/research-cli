"""Bounded, owner-scoped jobs for the single-process Research API."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import stat
import tempfile
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from io import BytesIO
from itertools import islice
from pathlib import Path, PureWindowsPath
from threading import Condition, Thread
from time import monotonic


Runner = Callable[[list[str], dict[str, str], Path, float], dict]
_MAX_JSON = 8 * 1024 * 1024
_MAX_ARTIFACTS = 25 * 1024 * 1024
_ID_BYTES = len(b'"id":"' + b'0' * 32 + b'",')


class Busy(Exception):
    """The caller or service has exhausted its admission budget."""


def _encode(**payload) -> bytes:
    # Stop on overflow instead of building arbitrarily large nested responses.
    encoder = json.JSONEncoder(allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    body = BytesIO()
    for text in encoder.iterencode(payload):
        if body.tell() + len(text) + _ID_BYTES > _MAX_JSON:
            raise ValueError
        body.write(text.encode())
        if body.tell() + _ID_BYTES > _MAX_JSON:
            raise ValueError
    return body.getvalue()


_FAILED = _encode(status="failed", error={"code": "job_failed", "message": "Job failed."})
_TIMEOUT = _encode(status="failed", error={"code": "timed_out", "message": "Job deadline exceeded."})


def _search_key(argv: list[str], environ: dict[str, str]) -> bytes | None:
    if len(argv) < 3 or argv[0] not in {"brave", "exa", "firecrawl"} or argv[1] != "search":
        return None
    if any(arg.partition("=")[0] in {"--scrape", "--text", "--highlights"} for arg in argv[2:]):
        return None
    # Keep neither the original query nor the environment in the cache index.
    return hashlib.sha256(_encode(argv=argv, env=sorted(environ.items()))).digest()


def _read_file(directory: Path, relative: str, remaining: int) -> bytes:
    parts = relative.split("/")
    if "\\" in relative or PureWindowsPath(relative).drive or any(p in ("", ".", "..") for p in parts):
        raise ValueError
    # Open each component relative to the preceding handle. A resolve-then-open
    # check would follow a symlink substituted between the two operations.
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(directory, flags | os.O_DIRECTORY)
    try:
        for i, part in enumerate(parts):
            mode = os.O_DIRECTORY if i < len(parts) - 1 else os.O_NONBLOCK
            child = os.open(part, flags | mode, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > remaining:
            raise ValueError
        with open(fd, "rb", closefd=False) as stream:
            data = stream.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise ValueError
        return data
    finally:
        os.close(fd)


def _collect(directory: Path, output: dict) -> tuple[bytes, dict[str, bytes], bool]:
    if "error" in output:
        error = output["error"]
        code, message = error["code"], error["message"]
        if not isinstance(code, str) or not isinstance(message, str):
            raise ValueError
        body = _encode(status="failed", error={"code": code, "message": message})
        paths = {}
        cacheable = False
    else:
        result, partial, paths = output["result"], output["partial"], output["files"]
        if not isinstance(result, dict) or not isinstance(partial, bool) or not isinstance(paths, dict):
            raise ValueError
        body = _encode(status="succeeded", result=result, partial=partial)
        cacheable = not partial and not paths
    if directory.name.encode() in body or len(paths) > 1024:
        raise ValueError
    files = {}
    remaining = _MAX_ARTIFACTS
    for file_id, relative in paths.items():
        if not re.fullmatch(r"[0-9a-f]{32}", file_id):
            raise ValueError
        files[file_id] = _read_file(directory, relative, remaining)
        remaining -= len(files[file_id])
    return body, files, cacheable


@dataclass(slots=True)
class _Job:
    owner: str
    deadline: float
    telegram: bool
    id: str = field(default_factory=lambda: secrets.token_hex(16))
    body: bytes | None = None
    file_ids: tuple[str, ...] = ()
    cost: int = 0
    expires: float = 0
    cache_key: bytes | None = None
    cache_until: float = 0


_Request = tuple[_Job, list[str], dict[str, str]]


class Jobs:
    """Run validated provider-first argv. The runner must enforce its time budget.

    Only scheduling and publication hold the condition lock. Runner calls,
    filesystem work and JSON encoding/decoding all happen outside it.
    """

    def __init__(self, runner: Runner, *, deadline: float = 120, workers: int = 4,
                 queue_size: int = 32, per_owner: int = 2, rate: int = 60,
                 ttl: float = 900, cache_ttl: float = 30, max_jobs: int = 256,
                 max_bytes: int = 128 * 1024 * 1024, shared_limits: bool = False):
        if any(n < 1 for n in (workers, queue_size, per_owner, rate, max_jobs)):
            raise ValueError("Job limits must be positive")
        if not all(map(math.isfinite, (deadline, ttl, cache_ttl))) or min(deadline, ttl) <= 0 or cache_ttl < 0:
            raise ValueError("Invalid job lifetime")
        if max_bytes < len(_TIMEOUT) + _ID_BYTES:
            raise ValueError("Retention budget too small")
        self._runner = runner
        self._deadline, self._ttl, self._cache_ttl = deadline, ttl, cache_ttl
        self._queue_size, self._per_owner, self._rate = queue_size, per_owner, rate
        self._shared_limits = shared_limits
        self._max_jobs, self._max_bytes = max_jobs, max_bytes
        self._cv = Condition()
        self._closed = False
        self._jobs: dict[str, _Job] = {}
        self._queue: list[_Request] = []
        self._active: dict[str, _Job] = {}
        self._finished: deque[_Job] = deque()
        self._files: dict[tuple[str, str], bytes] = {}
        self._retained = 0
        self._rates: dict[str, deque[float]] = {}
        self._workers = [Thread(target=self._worker, name=f"research-job-{i}") for i in range(workers)]
        for worker in self._workers:
            worker.start()

    def submit(self, owner: str, argv: list[str], environ: dict[str, str]) -> dict:
        if len(owner) > 512 or len(argv) + len(environ) > 2048:
            raise Busy
        if sum(map(len, argv)) + sum(map(len, environ)) + sum(map(len, environ.values())) > 256 * 1024:
            raise Busy
        argv, environ = argv.copy(), environ.copy()
        key = _search_key(argv, environ)
        # Network scopes isolate jobs, files and cache entries, not admission budgets.
        budget = "" if self._shared_limits else owner
        with self._cv:
            now = monotonic()
            self._expire(now)
            for name in [name for name, times in self._rates.items() if times[-1] <= now - 60]:
                del self._rates[name]
            if self._closed or (budget not in self._rates and len(self._rates) >= 1024):
                raise Busy
            times = self._rates.get(budget, deque())
            while times and times[0] <= now - 60:
                times.popleft()
            if len(times) >= self._rate:
                raise Busy
            # Only original successes from the last 32 completions qualify.
            # Hits get a fresh ID but cannot extend the original cache window.
            cached = None
            if key is not None:
                cached = next((j.body for j in islice(reversed(self._finished), 32)
                               if j.owner == owner and j.cache_key == key and now < j.cache_until), None)
            if cached is None and len(self._queue) >= self._queue_size:
                raise Busy
            times.append(now)
            self._rates[budget] = times
            job = _Job(owner, now + self._deadline, argv[:1] == ["telegram"], cache_key=key)
            self._jobs[job.id] = job
            if cached is None:
                self._queue.append((job, argv, environ))
                self._cv.notify_all()
                return {"id": job.id, "status": "queued"}
            self._finish(job, now, cached, {})
        return {"id": job.id, **json.loads(cached)}

    def get(self, owner: str, job_id: str, wait: float = 0) -> dict | None:
        until = monotonic() + max(0, wait)
        with self._cv:
            while True:
                now = monotonic()
                self._expire(now)
                job = self._jobs.get(job_id)
                if job is None or job.owner != owner:
                    return None
                if job.body is not None:
                    break
                if now >= until:
                    return {"id": job_id, "status": "running" if job_id in self._active else "queued"}
                self._cv.wait(min(until, job.deadline) - now)
        return {"id": job_id, **json.loads(job.body)}

    def file(self, owner: str, file_id: str) -> bytes | None:
        with self._cv:
            self._expire(monotonic())
            return self._files.get((owner, file_id))

    def close(self) -> None:
        """Stop admission, drain accepted jobs and release retained responses."""
        with self._cv:
            self._closed = True
            self._cv.notify_all()
        for worker in self._workers:
            worker.join()
        with self._cv:
            self._rates.clear()
            while self._finished:
                self._evict()

    def _evict(self) -> None:
        job = self._finished.popleft()
        self._retained -= job.cost
        del self._jobs[job.id]
        for file_id in job.file_ids:
            del self._files[job.owner, file_id]

    def _finish(self, job: _Job, now: float, body: bytes, files: dict[str, bytes], cacheable=False) -> None:
        cost = len(body) + _ID_BYTES + sum(map(len, files.values()))
        if cost > self._max_bytes or any((job.owner, fid) in self._files for fid in files):
            body, files, cacheable, cost = _FAILED, {}, False, len(_FAILED) + _ID_BYTES
        while len(self._finished) >= self._max_jobs or self._retained + cost > self._max_bytes:
            self._evict()
        job.body, job.file_ids, job.cost, job.expires = body, tuple(files), cost, now + self._ttl
        if cacheable and cost <= 256 * 1024:
            job.cache_until = now + self._cache_ttl
        else:
            job.cache_key = None
        self._retained += cost
        self._finished.append(job)
        for file_id, content in files.items():
            self._files[job.owner, file_id] = content
        self._cv.notify_all()

    def _expire(self, now: float) -> None:
        while self._finished and self._finished[0].expires <= now:
            self._evict()
        while self._queue and self._queue[0][0].deadline <= now:
            job, _, _ = self._queue.pop(0)
            self._finish(job, now, _TIMEOUT, {})
        for job in self._active.values():
            # A late runner still consumes its slot and Telegram lock, but can
            # never replace this terminal reply, even after it has expired.
            if job.body is None and job.deadline <= now:
                self._finish(job, now, _TIMEOUT, {})

    def _ready(self, job: _Job) -> bool:
        active = [j for j in self._active.values() if self._shared_limits or j.owner == job.owner]
        return len(active) < self._per_owner and not (job.telegram and any(j.telegram for j in active))

    def _take(self) -> _Request | None:
        with self._cv:
            while True:
                now = monotonic()
                self._expire(now)
                if self._closed and not self._queue:
                    return None
                for i in range(len(self._queue)):
                    if self._ready(self._queue[i][0]):
                        job = self._queue[i][0]
                        self._active[job.id] = job
                        return self._queue.pop(i)
                wake = [j.deadline for j in self._active.values() if j.body is None]
                if self._queue:
                    wake.append(self._queue[0][0].deadline)
                if self._finished:
                    wake.append(self._finished[0].expires)
                self._cv.wait(min(wake) - now if wake else None)

    def _worker(self) -> None:
        while request := self._take():
            self._run(*request)
            del request  # Do not keep the previous caller's environment while idle.

    def _run(self, job: _Job, argv: list[str], environ: dict[str, str]) -> None:
        outcome = (_TIMEOUT, {}, False)
        try:
            with tempfile.TemporaryDirectory(prefix="research-") as temp:
                directory = Path(temp)
                remaining = job.deadline - monotonic()
                if remaining > 0:
                    output = self._runner(argv, environ, directory, remaining)
                    if monotonic() < job.deadline:
                        outcome = _collect(directory, output)
        except (Exception, SystemExit):
            outcome = (_FAILED, {}, False)
        with self._cv:
            now = monotonic()
            self._expire(now)
            del self._active[job.id]
            if job.body is None:
                self._finish(job, now, *outcome)
            else:
                self._cv.notify_all()
