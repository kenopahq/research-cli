# 2026-12-31 — h1-network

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

- [branch: detached] [rev: dae7b0c2cca4] Verified the assigned detached base dae7b0c2cca4 was clean. Work is local only: test the explicit private network mode and the two-file client with isolated offline fixtures. The lead owns integration and deployment.
- [branch: detached] [rev: dae7b0c2cca4] Added explicit --tailnet access without a caller registry, bearer header or personal provider sessions. Each HTTPS client invocation owns its jobs, files and cache via a fresh private scope. The network shares the existing rate and concurrency limits.
- [branch: detached] [rev: dae7b0c2cca4] Seven focused tests failed before implementation, then passed. A copied-scope test exposed argument forwarding before the guard was added. With an empty environment plus temporary HOME and TMPDIR, PATH, locale, bytecode and PYTHONPATH=src, /tmp/rc-venv/bin/python -B -m unittest discover -s tests -v passed all 318 tests, including Unix ingress and the copied-scope check. Built and inspected the two-file archive. Only offline fixtures were used; no deployment or live edge was verified.
- [branch: detached] [rev: dae7b0c2cca4] Memory: reviewed; unchanged.
- [branch: detached] [rev: dae7b0c2cca4] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: dae7b0c2cca4] Decisions: reviewed; no new decisions.
