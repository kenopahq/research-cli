# 2026-12-30 — hosted-api

## Context 0bff2955de74

<!-- agent-kit:context:begin -->
Branch: main
Revision: 0bff2955de7417f7162087f613568eaacb8a9ddf
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 0bff2955de74] Source: v0.15.2, clean and synchronized. Plan: serve a strict v1 subset of native research commands in per-job isolated processes, with per-caller tokens and temporary files. Briefs: hosted-dispatch owns provider validation, hosted-jobs owns bounded queues and files, hosted-client owns an isolated two-file skill, hosted-image owns Docker/Compose and container smoke. Each owns focused tests, an independent worktree and log. Lead owns contracts, HTTP, process isolation, end-to-end proofs, release integration and owner coordination. Review before landing. Retain the native fallback until authorized private rollout succeeds.

## Context 0bff2955de74

<!-- agent-kit:context:begin -->
Branch: feat/hosted-research-api
Revision: 0bff2955de7417f7162087f613568eaacb8a9ddf
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Integration on a local feature branch to avoid the main release trigger. The default socket is absent and unprivileged user mappings are not permitted. Use an approved isolated runner for real Docker execution. Shared skill owner advises pilot first and a separate explicit decision before switching the shared default.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Additional brief: hosted-publish owns the opt-in paired pipeline callers, test Dockerfile, digest check and evidence writer with offline contract tests. Lead owns disposable pilot CI, documentation and release interlock review. No workflows will be enabled on an external host by this change alone.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] First integrated snapshot: 17 API and E2E tests passed in 5.850s with a disposable HOME and loopback fixtures, including native parity, two identities, offline real worker, deadline, partial TGStat search, and exact file bytes. The private ingress design only accepts user assertions over a restricted Unix socket. The shared Teams hostname cannot identify end users. Managed production publication and shared skill replacement remain opt-in.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] User selected “Run the branch-only pilot”. Scope: reviewed feature branch and necessary fixes, disposable Ubuntu CI with no vendor credentials, and seven-day two-file archive. No main push, image publishing, deployment or shared default change. Review briefs: hosted-api-review checks identity, limits, files and allowed provider code. hosted-delivery-review checks paired client, container, disabled publication and pilot safety. Review the combined candidate before committing or pushing.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] User direction “go” covered a hosted API and a standalone skill. Keep the existing CLI until a separate migration succeeds. Verification brief: hosted-context scout runs the exact offline checks suite from the Docker test allowlist and the shipped smoke probe against a disposable loopback backend. The two independent reviews cover this same integration candidate. The lead also runs full discovery.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Integrated candidate 3f2e85a8 passed 291 tests, including 88 hosted tests, in 40.766s. Independent review found synthetic protected X, ambiguous TGStat targets, unchecked spreadsheet rows and filtered Telegram warnings. Briefs: hosted-dispatch fixes eligibility before projection or enrichment and preserves partial status; hosted-xlsx builds a bounded standard-library workbook from eligible public hits with regression tests. Lead integrates the public export route, fixes the monitoring cap check and isolates the future publishing templates. The current public source cannot call private reusable workflows.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] The restricted checks copy of tree 3f2e85a8 passed 66 tests and a real disposable loopback probe. The public source and private pipeline visibility were confirmed read-only. Initially the large TGStat index made a valid one-hit probe fail, and the production callers were in the active directory. Focused checks failed as expected, then all 13 passed after the fixes. YAML and syntax checks, offline Compose config with a digest and links passed. New public-only export tests first failed on the unrestricted endpoint and absent page warning.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] On the integrated branch the new per-operation credentials test failed on five commands. Restricted the settings before enqueueing. All 12 API and pair-compatibility tests then passed, with 11 credential variants and exact client/server maps. Reviewed detached d1205c5 on 3d8e4ec, checked the tree and diff hashes, and applied only the writer and tests. All 8 workbook tests passed. A separate spreadsheet engine opened the generated 1,658-byte XLSX, SHA-256 78189038e159b1c89e97807969f5df008d1cffd0c4d8b38dad489d793b3f2a0b, and converted Public posts to the expected eight CSV headings and exact data row.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Reviewed detached fix 15679a5 on 3d8e4ec. Its tree and diff hashes matched. Applied the committed product and test changes. Six additional assertions initially failed on the old export dispatch, adjacent markup and ambiguous channel routes. Restricted parsed metadata to each closed card, shared the public name policy, and replaced upstream spreadsheets with validated public hits. The 88 selected tests executed successfully but an extra, nonexistent test_x module caused exit 1. X tests live under test_cli, test_providers and test_branches; run full discovery. Second review briefs on pinned source 38b8415e: hosted-api-review verifies resolved findings and public exports, hosted-delivery-review verifies pilot safety and client semantics, hosted-context verifies the restricted six-suite copy and real loopback smoke. Lead verifies full discovery and gates.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] On source tree 38b8415edf12902839292f8b3244feb24f71a251, Python 3.14.4 full discovery with temporary HOME, blocked external proxies and PYTHONPATH=src passed all 312 tests (109 hosted, 203 native) in 43.965s, exit 0. No skips. Rechecked the reviewed code against the tree. Verified the sole push destination, permissions, GitHub Actions read access, unchanged remote main 0bff2955, absent pilot branch, native version and release workflows. Registry publishing, service rollout, live accounts and shared replacement are out of scope. The native CLI remains the fallback.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Memory: reviewed; unchanged.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Lessons: reviewed; no new lessons.
- [branch: feat/hosted-research-api] [rev: 0bff2955de74] Decisions: reviewed; no new decisions.
