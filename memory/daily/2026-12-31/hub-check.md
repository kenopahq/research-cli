# 2026-12-31 — hub-check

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

- [branch: detached] [rev: 932b08a9a3d0] Wrote eight offline registry metadata tests first. All eight failed on the missing manual workflow (exit 1). The linked worktree started with a clean index at the assigned revision.
- [branch: detached] [rev: 932b08a9a3d0] Added a manual-only, registered-main check of dublok/research-cli, separate from publication. It exchanges the assignment only with Docker Hub, checks exact identity, and emits three fixed flags. No deployment, network, real credentials or workflow run.
- [branch: detached] [rev: 932b08a9a3d0] A ninth test caught acceptance of a short response with valid JSON (red, exit 1). The check now rejects declared-length mismatches and oversized bodies. All nine tests passed both in the venv and under isolated system Python; 36 adjacent publisher and image tests passed. YAML parsing, inline compilation and import checks passed (all final exits 0). Live metadata and grants remain unverified.
- [branch: detached] [rev: 932b08a9a3d0] Memory: reviewed; unchanged.
- [branch: detached] [rev: 932b08a9a3d0] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 932b08a9a3d0] Decisions: reviewed; no new decisions.
