# 2026-12-30 — hosted-jobs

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

- [branch: detached] [rev: 0bff2955de74] Started at 0bff295 in a clean detached worktree. Scope: owner-scoped in-memory jobs, deadlines, artifact confinement and focused offline tests. The lead owns the runner and integration suite.
- [branch: detached] [rev: 0bff2955de74] Verified isolated imports (tests is a namespace package). The initial offline test run failed before implementation because research_cli.hosted was missing. The first implementation passed all 12 focused tests in 0.494s. Review then expanded coverage for concurrent admission, duplicate file IDs, near-limit UTF-8 results and late completions.
- [branch: detached] [rev: 0bff2955de74] Implemented bounded jobs, caller-specific rate and concurrency controls, per-owner Telegram serialization, total deadlines, short search caching, TTL and global FIFO retention. Artifact reads use directory handles and reject links, traversal and over-budget files. Reproduced a runner SystemExit leaving a job running, then caught it without exposing exceptions. Isolated python -W error::ResourceWarning -m unittest tests.test_hosted_jobs -v passed all 14 tests in 0.537s (exit 0); the private temporary directory was empty afterward. No network or live provider calls. Integration belongs to the lead.
- [branch: detached] [rev: 0bff2955de74] Memory: reviewed; unchanged.
- [branch: detached] [rev: 0bff2955de74] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 0bff2955de74] Decisions: reviewed; no new decisions.
