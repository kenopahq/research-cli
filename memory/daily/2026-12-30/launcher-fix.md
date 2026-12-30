# 2026-12-30 — launcher-fix

## Context 2100aaa360c1

<!-- agent-kit:context:begin -->
Branch: detached
Revision: 2100aaa360c137d9a55d84d87c995bc8e1a587aa
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: 2100aaa360c1] At clean detached 2100aaa, added offline Linux onefile regression cases using run_self_update, injected holders and MapTransport. Before the fix, test_update.OnefileUpdateTests failed in three subtests: explicit and automatic updates returned busy instead of updated, and a late holder never reached the second scan (1 vs 2). The ordinary parent stayed busy. Used /tmp/rc-venv/bin/python with an isolated HOME, PYTHONDONTWRITEBYTECODE=1 and PYTHONPATH=src:tests.
- [branch: detached] [rev: 2100aaa360c1] The shared holder check now exempts the direct parent only for a frozen onefile main process updating its resolved executable. Require a matching nonempty _MEIPASS and _PYI_APPLICATION_HOME_DIR plus _PYI_PARENT_PROCESS_LEVEL=1. The holder scan, wait PID handling, timeouts, locking and Windows path are unchanged.
- [branch: detached] [rev: 2100aaa360c1] Verification: /tmp/rc-venv/bin/python -m unittest -v test_update passed all 36 tests with an isolated HOME, PYTHONDONTWRITEBYTECODE=1 and PYTHONPATH=src:tests. The self-plus-launcher pair passed both checks in explicit and automatic modes. Another holder blocked before and under the run lock, including the PID named for the background wait. Ordinary, onedir, worker and different-target parents still blocked. The lead owns the full suite and packaged integration checks.
- [branch: detached] [rev: 2100aaa360c1] Memory: reviewed; unchanged.
- [branch: detached] [rev: 2100aaa360c1] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 2100aaa360c1] Decisions: reviewed; no new decisions.
