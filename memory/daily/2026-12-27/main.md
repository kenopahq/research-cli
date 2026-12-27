# 2026-12-27 — main

## Context d8890538a3f2

<!-- agent-kit:context:begin -->
Branch: main
Revision: d8890538a3f2c94926df8070ac56f258b9d6bbd3
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: d8890538a3f2] X/Twitter backend: x thread now uses public api.fxtwitter.com /2/conversation (no auth); x search keeps logged-in GraphQL cookies; bootstrap falls back from x.com/home to x.com/ when Cloudflare challenges /home. Verified 182 unit tests pass and live x search/x thread succeed. Commit d74471b merged origin/main at d889053; installed updated zipapp to ~/.local/bin/research-cli.
- [branch: main] [rev: d8890538a3f2] Memory: reviewed; unchanged.
- [branch: main] [rev: d8890538a3f2] Lessons: reviewed; no new lessons.
- [branch: main] [rev: d8890538a3f2] Decisions: reviewed; no new decisions.

## Context e5274ec9f321

<!-- agent-kit:context:begin -->
Branch: main
Revision: e5274ec9f32175a9e3a34c135996b2c14d55688c
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: e5274ec9f321] Release workflow fix: the v0.14.0 Release binaries run was cancelled because macos-14 is no longer a supported GitHub-hosted runner label, so the publish job was skipped and no GitHub Release was created (tag v0.14.0 exists, release does not). Switched the Darwin-arm64 freeze job to macos-15 and documented retired macos-14; reran 182 unit tests (OK).
- [branch: main] [rev: e5274ec9f321] Memory: reviewed; unchanged.
- [branch: main] [rev: e5274ec9f321] Lessons: reviewed; no new lessons.
- [branch: main] [rev: e5274ec9f321] Decisions: reviewed; no new decisions.
