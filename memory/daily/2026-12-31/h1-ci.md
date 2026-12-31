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

## Context 4f4e93f7274e

<!-- agent-kit:context:begin -->
Branch: detached
Revision: 4f4e93f7274ec4c40a76f82e149befe3bf032256
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: 4f4e93f7274e] Follow-up supersedes the earlier anonymous-pull assumption: the target must be a pre-provisioned private Docker Hub repository. Keep the existing release route. Validate a single push digest and pull during temporary login, then remove the credentials before the local digest smoke.
- [branch: detached] [rev: 4f4e93f7274e] Image builds and smokes without a registry login, tags that local image, rechecks main, then uses only the dedicated RESEARCH_DOCKERHUB_USERNAME and RESEARCH_DOCKERHUB_TOKEN grants. The inline step accepts one full-SHA push summary, pulls the linux/amd64 digest and clears the temporary login. The local smoke verifies platform and revision without pulling again. The original three-argument smoke still pulls.
- [branch: detached] [rev: 4f4e93f7274e] The tests failed first on the missing private path, duplicate webhook fields, dedicated grant names, logout failure and architecture check. All 33 focused publish/image tests then passed with isolated fixtures. YAML, Bash syntax, ShellCheck, pinned actions and grant scoping passed. The native release, Checks trigger, pilot and inactive templates did not change.
- [branch: detached] [rev: 4f4e93f7274e] The evidence helper requires the configured Checks ID and exact name/path, regardless of optional duplicate metadata. No real webhook sample was available locally. No live GitHub event, registry visibility, Docker command, credential or deployment was exercised. The operator must verify private repository provisioning and scope.
- [branch: detached] [rev: 4f4e93f7274e] Memory: reviewed; unchanged.
- [branch: detached] [rev: 4f4e93f7274e] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 4f4e93f7274e] Decisions: reviewed; no new decisions.
