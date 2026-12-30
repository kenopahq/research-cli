# 2026-12-30 — hosted-dispatch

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

- [branch: detached] [rev: 0bff2955de74] Started the hosted dispatcher at a clean detached 0bff2955. Confirmed worktree CLI imports and isolated Telethon. Lead approved a narrow public-message and bounded-download policy hook for the native Telegram adapter. Synthetic transports only; no live vendors.
- [branch: detached] [rev: 0bff2955de74] Added strict native dispatch, isolated provider keys, error redaction, opaque file handles and a 25 MiB job budget. The opt-in Telegram message policy restricts reads to public channels and bounds media before writing. Red: hosted tests exited 1 before implementation. Expanded regressions also caught ordinary Basic prose, credential rejection, validation, missing-session fallback and export error pages before fixes. Green: isolated python -m unittest tests.test_hosted_dispatch tests.test_telegram tests.test_tgstat -v passed 51 tests with no skips (exit 0). All allowed operations exercised with synthetic HTTP, fake Telegram clients and local fixtures only. Lead owns integration and live behavior is unverified.
- [branch: detached] [rev: 0bff2955de74] Memory: reviewed; unchanged.
- [branch: detached] [rev: 0bff2955de74] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 0bff2955de74] Decisions: reviewed; no new decisions.
