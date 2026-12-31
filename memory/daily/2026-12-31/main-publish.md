# 2026-12-31 — main-publish

## Context 932b08a9a3d0

<!-- agent-kit:context:begin -->
Branch: detached
Revision: 932b08a9a3d069cdb463c6be13845d9b0c421422
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: 932b08a9a3d0] At 932b08a9a3d0 the linked worktree started with a clean, independent index. The new offline publication regressions failed before workflow edits: 5 of 25 failures, exit 1. They exposed the old message gate, missing client upload, push-triggered native release, obsolete publisher aliases and routing dependency.
- [branch: detached] [rev: 932b08a9a3d0] Checks now builds Dockerfile.checks and uploads the two-file client on main pushes regardless of enrollment or commit subject. Native binaries require a manual dispatch on the exact main ref. The enabled Image workflow requires repository 1348607650, the configured docker.io/dublok/research-cli destination and a successful matching Checks job attempt. Only the inline registry step references the two managed publisher secrets.
- [branch: detached] [rev: 932b08a9a3d0] With a temporary HOME and PYTHONPATH=src, /tmp/rc-venv/bin/python -B passed all 25 publication tests and then all 131 hosted tests, including the final API failure guard. PyYAML accepted all three files. bash -n accepted 19 steps after expression substitution. The native jobs and pilot bundle steps matched their prior definitions. All checks exited 0 after the implementation.
- [branch: detached] [rev: 932b08a9a3d0] Two shipped bundler runs produced identical archives: SHA-256 58a06df9d5aba3c18dc4bc33f647cb5d80efe82462af33b33b62abfd24d05081. The two regular files matched the source and modes 0644 and 0755. This is offline fixture evidence only. No live credentials, registry, release, publication or deployment were tested. The operator must verify registry privacy and access before enrollment.
- [branch: detached] [rev: 932b08a9a3d0] Memory: reviewed; unchanged.
- [branch: detached] [rev: 932b08a9a3d0] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 932b08a9a3d0] Decisions: reviewed; no new decisions.

## Context 8cf37b9af747

<!-- agent-kit:context:begin -->
Branch: detached
Revision: 8cf37b9af747117897c22fbe592618868cfe2ce4
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: 8cf37b9af747] At 8cf37b9a the new publish-only retry test reproduced five false accepts before workflow edits: enrollment off, missing target, wrong target, wrong repository and changed Checks ID. The old pre-login step already rejected a stale tip. The 26-test publication run exited 1 with those five subtest failures and a missing workflow fragment.
- [branch: detached] [rev: 8cf37b9af747] The publish-only pre-login step now checks the exact repository and configured destination. It calls the shipped evidence check for enrollment, workflow ID, event and current main tip. Offline fixtures drove the shipped shell and Python without rerunning validate. They rejected the five prior false accepts and the stale SHA, and accepted the matching run. No registry access, push, release or deployment occurred.
- [branch: detached] [rev: 8cf37b9af747] Fresh temporary homes: 26/26 publication tests and 132/132 hosted tests passed with no skips. PyYAML accepted the workflow without duplicate keys. Only the step immediately before registry changed against 8cf37b9a. All six Bash steps passed bash -n. Each check exited 0 after the fix.
- [branch: detached] [rev: 8cf37b9af747] Memory: reviewed; unchanged.
- [branch: detached] [rev: 8cf37b9af747] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 8cf37b9af747] Decisions: reviewed; no new decisions.
