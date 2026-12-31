# 2026-12-31 — h1-ci

## Context dae7b0c2cca4

<!-- agent-kit:context:begin -->
Branch: detached
Revision: dae7b0c2cca48ba4cb0d4bdd03c42d3427e32634
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: dae7b0c2cca4] Preparing a local review candidate in a clean detached worktree. Only an explicit deploy(hosted): main push may produce a registry image. Preserve the feature pilot and normal native releases. No activation, live services, credentials or publication.
- [branch: detached] [rev: dae7b0c2cca4] Added GitHub-hosted Checks and Image with an exact main commit guard. Image checks the successful Checks job attempt, runs the private-environment push without a checkout build context, then logs out before testing the exact digest and writing v1 evidence. The target must support anonymous pulls. The release guard uses case-sensitive shell matching because Actions expressions ignore case.
- [branch: detached] [rev: dae7b0c2cca4] The focused tests first failed on missing workflows, missing release guard and missing evidence checks. Then all 16 passed. All 316 offline unit tests passed under an isolated home. Validated YAML, pinned actions, Bash syntax and ShellCheck. Compared the native jobs with the base: only routing changed. No live CI, Docker build, registry, approval, activation or deployment was exercised.
- [branch: detached] [rev: dae7b0c2cca4] Memory: reviewed; unchanged.
- [branch: detached] [rev: dae7b0c2cca4] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: dae7b0c2cca4] Decisions: reviewed; no new decisions.
