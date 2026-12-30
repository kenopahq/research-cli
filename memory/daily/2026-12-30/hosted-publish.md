# 2026-12-30 — hosted-publish

## Context 0bff2955de74

<!-- agent-kit:context:begin -->
Branch: detached
Revision: 0bff2955de7417f7162087f613568eaacb8a9ddf
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: 0bff2955de74] Added opt-in hosted Checks and Image callers. They use read-only contents access and pinned reusable workflows. Native releases still advance main. The checks build runs the five hosted suites in its final stage with a restricted context.
- [branch: detached] [rev: 0bff2955de74] Both evidence phases bind the actual Checks event to the live GitHub main ref. The smoke hook pulls the exact amd64 digest and verifies its revision. No live GitHub, registry, Docker engine, merge or deployment was attempted.
- [branch: detached] [rev: 0bff2955de74] Verified offline: new tests first failed on absent implementation, context omissions, reused run IDs and a newline in a label. All 11 publishing tests then passed. This isolated checkout passed 214 tests, bash -n, ShellCheck and YAML validation. The lead owns the combined hosted integration run.
- [branch: detached] [rev: 0bff2955de74] Memory: reviewed; unchanged.
- [branch: detached] [rev: 0bff2955de74] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 0bff2955de74] Decisions: reviewed; no new decisions.
