from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import patch

from research_cli.hosted.jobs import Busy, Jobs


SEARCH = ["brave", "search", "example"]
FILE_ID = "abcde012" * 4
MIB = 1024 * 1024


def success(**result):
    return {"result": result, "partial": False, "files": {}}


def artifact(directory, content=b"example", file_id=FILE_ID):
    (directory / "data").mkdir()
    (directory / "data/report.txt").write_bytes(content)
    response = success(path={"file_id": file_id, "name": "report.txt", "size": len(content)})
    response["files"] = {file_id: "data/report.txt"}
    return response


class HostedJobsTests(unittest.TestCase):
    def jobs(self, runner, **limits):
        jobs = Jobs(runner, **limits)
        self.addCleanup(jobs.close)
        return jobs

    def run_job(self, jobs, owner="alice", argv=SEARCH, env=None):
        job = jobs.submit(owner, argv, env or {})
        reply = jobs.get(owner, job["id"], wait=3)
        self.assertIn(reply["status"], ("succeeded", "failed"))
        return reply

    def clock(self):
        self.offset = 0
        self.enterContext(patch("research_cli.hosted.jobs.monotonic", lambda: time.monotonic() + self.offset))

    def test_owner_only_snapshots_and_short_wait(self):
        entered, release = Event(), Event()

        def runner(argv, environ, directory, remaining):
            entered.set()
            release.wait(5)
            return success(results=[{"value": 1}])

        jobs = self.jobs(runner)
        self.addCleanup(release.set)
        ticket = jobs.submit("alice", SEARCH, {})
        job_id = ticket["id"]
        self.assertRegex(job_id, r"^[0-9a-f]{32}$")
        self.assertEqual(ticket, {"id": job_id, "status": "queued"})
        self.assertTrue(entered.wait(2))
        self.assertIsNone(jobs.get("bob", job_id, wait=1))
        self.assertIsNone(jobs.get("alice", "0" * 32))
        self.assertEqual(jobs.get("alice", job_id, wait=.01), {"id": job_id, "status": "running"})
        release.set()
        reply = jobs.get("alice", job_id, wait=3)
        self.assertEqual(reply, {"id": job_id, "status": "succeeded", "partial": False,
                                 "result": {"results": [{"value": 1}]}})
        reply["result"]["results"].clear()
        self.assertEqual(jobs.get("alice", job_id)["result"], {"results": [{"value": 1}]})
        self.assertIsNone(jobs.get("bob", job_id))

    def test_bounded_queue_copies_inputs_and_debits_queue_time(self):
        self.clock()
        entered, release = Event(), Event()
        calls = []

        def runner(argv, environ, directory, remaining):
            calls.append((argv, environ, remaining))
            entered.set()
            release.wait(5)
            return success()

        jobs = self.jobs(runner, workers=1, queue_size=1, deadline=20)
        self.addCleanup(release.set)
        jobs.submit("alice", SEARCH, {})
        self.assertTrue(entered.wait(2))
        argv, env = SEARCH.copy(), {"PROFILE": "first"}
        pending = jobs.submit("bob", argv, env)
        argv.clear()
        env.clear()
        with self.assertRaises(Busy):
            jobs.submit("charlie", SEARCH, {})
        self.assertEqual(jobs.get("bob", pending["id"])["status"], "queued")
        self.offset += 7
        release.set()
        jobs.close()  # Drain the accepted queue before returning.
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][:2], (SEARCH, {"PROFILE": "first"}))
        self.assertTrue(0 < calls[1][2] <= 13)
        with self.assertRaises(Busy):
            jobs.submit("bob", SEARCH, {})

    def test_serializes_telegram_but_skips_blocked_jobs_for_other_work(self):
        entered = {name: Event() for name in ("tg1", "tg2", "web1", "web2", "bob")}
        release = Event()

        def runner(argv, environ, directory, remaining):
            entered[argv[-1]].set()
            release.wait(5)
            return success()

        jobs = self.jobs(runner, workers=3, per_owner=2)
        self.addCleanup(release.set)
        jobs.submit("alice", ["telegram", "search", "tg1"], {})
        self.assertTrue(entered["tg1"].wait(2))
        pending = jobs.submit("alice", ["telegram", "download", "tg2"], {})
        jobs.submit("alice", ["exa", "search", "web1"], {})
        self.assertTrue(entered["web1"].wait(2))
        jobs.submit("alice", ["exa", "search", "web2"], {})
        jobs.submit("bob", ["telegram", "search", "bob"], {})
        self.assertTrue(entered["bob"].wait(2))
        self.assertFalse(entered["tg2"].is_set())
        self.assertFalse(entered["web2"].is_set())
        release.set()
        self.assertEqual(jobs.get("alice", pending["id"], wait=3)["status"], "succeeded")
        self.assertTrue(entered["web2"].wait(2))

    def test_rate_limit_counts_hits_and_recovers_per_owner(self):
        self.clock()
        jobs = self.jobs(lambda *_: success(), rate=2)
        self.run_job(jobs)
        self.run_job(jobs)
        with self.assertRaises(Busy):
            jobs.submit("alice", SEARCH, {})
        self.run_job(jobs, "bob")
        self.offset += 61
        self.run_job(jobs)

    def test_shared_limits_apply_to_new_owners_without_sharing_results(self):
        entered, release = Barrier(3, timeout=3), Event()

        def runner(argv, environ, directory, remaining):
            if argv[-1] in ("first", "second"):
                entered.wait()
                release.wait(5)
            return success()

        jobs = self.jobs(runner, shared_limits=True, workers=4, per_owner=2, rate=4)
        self.addCleanup(release.set)
        jobs.submit("one", ["telegram", "search", "first"], {})
        telegram = jobs.submit("two", ["telegram", "search", "pending"], {})
        jobs.submit("three", ["brave", "search", "second"], {})
        entered.wait()
        web = jobs.submit("four", SEARCH, {})
        with self.assertRaises(Busy):
            jobs.submit("five", SEARCH, {})
        for owner, job in (("two", telegram), ("four", web)):
            self.assertEqual(jobs.get(owner, job["id"], wait=.05)["status"], "queued")
            self.assertIsNone(jobs.get("one", job["id"]))
        release.set()
        self.assertEqual(jobs.get("four", web["id"], wait=3)["status"], "succeeded")

    def test_simultaneous_submissions_cannot_exceed_either_owners_limit(self):
        jobs = self.jobs(lambda *_: success(), rate=3)
        start = Barrier(8, timeout=3)

        def submit(owner):
            start.wait()
            try:
                return owner, jobs.submit(owner, SEARCH, {})["id"]
            except Busy:
                return owner, None

        with ThreadPoolExecutor(max_workers=8) as clients:
            results = list(clients.map(submit, ["alice", "bob"] * 4))
        for owner in ("alice", "bob"):
            ids = {job_id for caller, job_id in results if caller == owner and job_id}
            self.assertEqual(len(ids), 3)
            for job_id in ids:
                self.assertEqual(jobs.get(owner, job_id, wait=3)["status"], "succeeded")

    def test_short_cache_keys_on_owner_arguments_and_environment(self):
        self.clock()
        calls = []

        def runner(argv, environ, directory, remaining):
            calls.append(argv)
            return success(call=len(calls))

        jobs = self.jobs(runner, cache_ttl=10)
        for provider in ("brave", "exa", "firecrawl"):
            argv = [provider, "search", "one"]
            first = self.run_job(jobs, argv=argv)
            second = self.run_job(jobs, argv=argv)
            self.assertEqual(first["result"], second["result"])
            self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(len(calls), 3)
        self.run_job(jobs, "bob", argv)
        self.run_job(jobs, argv=argv, env={"PROFILE": "different"})
        self.run_job(jobs, argv=[*argv, "--limit", "1"])
        self.assertEqual(len(calls), 6)
        self.offset += 11
        self.run_job(jobs, argv=argv)
        self.assertEqual(len(calls), 7)

    def test_never_caches_files_partials_errors_telegram_or_enriched_search(self):
        calls = []

        def runner(argv, environ, directory, remaining):
            calls.append(argv)
            if argv[-1] == "partial":
                return {**success(), "partial": True}
            if argv[-1] == "error":
                return {"error": {"code": "provider_error", "message": "Request failed."}}
            if argv[-1] == "file":
                return artifact(directory, file_id=f"{len(calls):032x}")
            return success()

        jobs = self.jobs(runner)
        for argv in (["telegram", "search", "one"], ["x", "search", "one"],
                     ["exa", "search", "one", "--text"], ["exa", "search", "one", "--highlights"],
                     ["firecrawl", "search", "one", "--scrape"], ["exa", "contents", "one"],
                     ["brave", "search", "partial"], ["brave", "search", "error"], ["brave", "search", "file"]):
            with self.subTest(argv=argv):
                before = len(calls)
                first = self.run_job(jobs, argv=argv)
                if argv[-1] == "error":
                    self.assertEqual(first["error"], {"code": "provider_error", "message": "Request failed."})
                second = self.run_job(jobs, argv=argv)
                self.assertEqual(second["status"], first["status"])
                self.assertEqual(len(calls), before + 2)

    def test_late_completion_and_expired_queue_cannot_publish(self):
        entered, release = Event(), Event()
        directories = []

        def runner(argv, environ, directory, remaining):
            if argv[-1] == "after":
                return success()
            directories.append(directory)
            entered.set()
            release.wait(5)
            return artifact(directory)

        jobs = self.jobs(runner, workers=1, deadline=.4)
        self.addCleanup(release.set)
        active = jobs.submit("alice", SEARCH, {})
        self.assertTrue(entered.wait(2))
        queued = jobs.submit("bob", SEARCH, {})
        for owner, job in (("alice", active), ("bob", queued)):
            result = jobs.get(owner, job["id"], wait=2)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["error"]["code"], "timed_out")
        release.set()
        self.assertEqual(self.run_job(jobs, argv=["exa", "search", "after"])["status"], "succeeded")
        self.assertEqual(jobs.get("alice", active["id"])["error"]["code"], "timed_out")
        self.assertEqual(len(directories), 1)
        self.assertFalse(directories[0].exists())
        self.assertIsNone(jobs.file("alice", FILE_ID))

    def test_private_artifacts_expire_with_the_job(self):
        self.clock()
        directories = []

        def runner(argv, environ, directory, remaining):
            directories.append((directory, list(directory.iterdir()), directory.stat().st_mode & 0o777))
            return artifact(directory)

        jobs = self.jobs(runner, ttl=10)
        reply = self.run_job(jobs)
        self.assertEqual(reply["result"]["path"], {"file_id": FILE_ID, "name": "report.txt", "size": 7})
        self.assertEqual(directories[0][1:], ([], 0o700))
        self.assertFalse(directories[0][0].exists())
        self.assertEqual(jobs.file("alice", FILE_ID), b"example")
        self.assertIsNone(jobs.file("bob", FILE_ID))
        self.assertIsNone(jobs.file("alice", "../report.txt"))
        self.offset += 11
        self.assertIsNone(jobs.file("alice", FILE_ID))
        self.assertIsNone(jobs.get("alice", reply["id"]))

    def test_duplicate_file_ids_never_replace_another_jobs_bytes(self):
        def runner(argv, environ, directory, remaining):
            return artifact(directory, argv[-1].encode())

        jobs = self.jobs(runner)
        first = self.run_job(jobs, argv=["telegram", "download", "one"])
        duplicate = self.run_job(jobs, argv=["telegram", "download", "two"])
        other = self.run_job(jobs, "bob", ["telegram", "download", "three"])
        self.assertEqual(first["status"], "succeeded")
        self.assertEqual(duplicate["status"], "failed")
        self.assertEqual(other["status"], "succeeded")
        self.assertEqual(jobs.file("alice", FILE_ID), b"one")
        self.assertEqual(jobs.file("bob", FILE_ID), b"three")

    def test_retention_limits_evict_complete_jobs_with_their_files(self):
        def runner(argv, environ, directory, remaining):
            if argv == SEARCH:
                return artifact(directory, b"a" * 700)
            return success(text="b" * 600)

        jobs = self.jobs(runner, max_bytes=1100, max_jobs=2)
        first = self.run_job(jobs)
        self.assertEqual(first["status"], "succeeded")
        self.assertIsNotNone(jobs.file("alice", FILE_ID))
        second = self.run_job(jobs, "bob", ["telegram", "search", "two"])
        self.assertIsNone(jobs.file("alice", FILE_ID))
        self.assertIsNone(jobs.get("alice", first["id"]))
        self.assertIsNotNone(jobs.get("bob", second["id"]))
        jobs = self.jobs(lambda *_: success(), max_jobs=2)
        first = self.run_job(jobs)
        for i in range(2):
            self.run_job(jobs, argv=["exa", "search", str(i)])
        self.assertIsNone(jobs.get("alice", first["id"]))

    def test_rejects_escapes_links_nonregular_files_and_bad_ids_atomically(self):
        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (outside / "file").write_bytes(b"outside")
        directories = []

        def runner(argv, environ, directory, remaining):
            directories.append(directory)
            (directory / "link").symlink_to(outside / "file")
            (directory / "nested").symlink_to(outside, target_is_directory=True)
            (directory / "hard").hardlink_to(outside / "file")
            os.mkfifo(directory / "pipe")
            reply = artifact(directory)
            file_id = "bad" if argv[-1] == "bad-id" else "b" * 32
            reply["files"][file_id] = "data/report.txt" if file_id == "bad" else argv[-1]
            return reply

        jobs = self.jobs(runner)
        for path in (str(outside / "file"), f"../{outside.name}/file", "link", "nested/file", "hard",
                     "pipe", "data", "data/../data/report.txt", "bad-id", "missing"):
            with self.subTest(path=path):
                reply = self.run_job(jobs, argv=["telegram", "download", path])
                self.assertEqual(reply["status"], "failed")
                self.assertNotIn(str(outside), json.dumps(reply))
                self.assertFalse(directories[-1].exists())
                self.assertIsNone(jobs.file("alice", FILE_ID))
                self.assertIsNone(jobs.file("alice", "b" * 32))
        self.assertEqual((outside / "file").read_bytes(), b"outside")

    def test_response_and_aggregate_artifact_size_limits(self):
        def runner(argv, environ, directory, remaining):
            if argv[-1] == "json":
                return success(text="ü" * (4 * MIB))
            if argv[-1] == "utf8":
                return success(text="ü" * (4 * MIB - 128))
            response = artifact(directory, b"1")
            with (directory / "second").open("wb") as f:
                f.truncate(25 * MIB)
            response["files"]["b" * 32] = "second"
            return response

        jobs = self.jobs(runner)
        self.assertEqual(self.run_job(jobs, argv=["brave", "search", "utf8"])["status"], "succeeded")
        for kind in ("json", "files"):
            reply = self.run_job(jobs, argv=["brave", "search", kind])
            self.assertEqual(reply["status"], "failed")
            self.assertNotIn("result", reply)
            self.assertIsNone(jobs.file("alice", FILE_ID))

    def test_exceptions_malformed_output_and_directory_paths_stay_private(self):
        directories = []

        def runner(argv, environ, directory, remaining):
            directories.append(directory)
            if argv[-1] == "exception":
                raise RuntimeError(f"private details: {directory}")
            if argv[-1] == "exit":
                raise SystemExit("private details")
            if argv[-1] == "path":
                return success(path=str(directory / "report.txt"))
            if argv[-1] == "invalid":
                return success(value=float("nan"))
            return success()

        jobs = self.jobs(runner, workers=1)
        for case in ("exception", "path", "invalid", "exit"):
            reply = self.run_job(jobs, argv=["brave", "search", case])
            self.assertEqual(reply["status"], "failed")
            self.assertNotIn("private details", json.dumps(reply))
            self.assertNotIn(str(directories[-1]), json.dumps(reply))
            self.assertFalse(directories[-1].exists())
        self.assertEqual(self.run_job(jobs)["status"], "succeeded")


if __name__ == "__main__":
    unittest.main()
