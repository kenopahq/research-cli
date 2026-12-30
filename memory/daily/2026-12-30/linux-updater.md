# 2026-12-30 — linux-updater

## Context 2100aaa360c1

<!-- agent-kit:context:begin -->
Branch: main
Revision: 2100aaa360c137d9a55d84d87c995bc8e1a587aa
Scope: checkout
Verification: Reproduced three failing subtests against v0.15.1 and verified the packaged launcher process pair
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 2100aaa360c1] Reproduced with official Linux x86_64 builds: 0.14.2 stayed unchanged when 0.15.1 was available, despite exit 0. A separate 0.14.1 run showed only the updater process and its own launcher operating on the same executable; the updater reported busy after 45.92 seconds. The zipapp did update to 0.15.1.
- [branch: main] [rev: 2100aaa360c1] Plan: reproduce the launcher conflict in a regression test and keep both replacement guards for other holders. One builder owns the updater and its tests. A packaging scout prepares a disposable PyInstaller environment and checks the real update path. An independent reviewer checks process safety before integration. The lead verifies the final diff, full suite, gates and upgrade guidance.
- [branch: main] [rev: 2100aaa360c1] PyInstaller 6.22.2 probes on Linux with Python 3.14.4 showed level 1 in both onefile and onedir builds. Only the onefile main process had an extraction home matching sys._MEIPASS and a parent running the same executable.
- [branch: main] [rev: 2100aaa360c1] Replayed the new tests on the original v0.15.1 archive. The automatic and explicit cases both returned busy instead of updated, and the post-lock regression stopped before the second check. On the patched candidate (updater blob fec6a1a, tests blob 1350403), all 202 tests passed with isolated HOME, nonlocal HTTP blocked and Telethon 1.46.0.

## Context 4582925f0c92

<!-- agent-kit:context:begin -->
Branch: main
Revision: 4582925f0c92b9904a1696745c8b71e2882d6eef
Scope: checkout
Verification: 203 unit tests, 45 focused checks and Linux x86_64 onefile automatic and concurrent manual update checks passed
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 4582925f0c92] Fast-forwarded local main to the independently reviewed updater commit 4582925. Added a negative regression for a different nonempty extraction home and documented one-time replacement for affected Linux clients. No command, version or release automation changes.
- [branch: main] [rev: 4582925f0c92] Packaged a copy of the v0.15.0 source with only the patched updater blob fec6a1a. Its ordinary --version invocation launched an updater that installed the public Linux x86_64 v0.15.1 asset in under two seconds. Verified the SHA-256 against the GitHub asset and ran the replacement. This validates the patched updater, not a published fix in v0.15.1.
- [branch: main] [rev: 4582925f0c92] With a real second frozen client using the same file against a local test fixture, --self-update returned busy in 46.12 seconds and preserved the original bytes. After the other client exited, the updater replaced the binary in 0.95 seconds with the correct release digest.
- [branch: main] [rev: 4582925f0c92] On the integrated main tree, 203 unit tests and the separate 45 updater and skill alignment checks passed. Confirmed the source and final test hashes after the harness restart. Local packaging used PyInstaller 6.22.2 and Python 3.14.4; CI uses Python 3.12.
- [branch: main] [rev: 4582925f0c92] Memory: reviewed; unchanged.
- [branch: main] [rev: 4582925f0c92] Lessons: reviewed; no new lessons.
- [branch: main] [rev: 4582925f0c92] Decisions: reviewed; no new decisions.
