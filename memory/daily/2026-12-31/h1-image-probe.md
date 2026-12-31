# 2026-12-31 — h1-image-probe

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

- [branch: detached] [rev: dae7b0c2cca4] Verified detached base dae7b0c2cca4 and isolated source imports. Extend only the offline hosted image smoke and its mock tests. Keep the bearer default, then run the same image with --tailnet and no config mount. The service change and real Docker run are outside this checkout.
- [branch: detached] [rev: dae7b0c2cca4] The image tests first failed on keyless capabilities and the missing second container. All 14 then passed. With a temporary HOME and PYTHONPATH=src, /tmp/rc-venv/bin/python -B -m unittest discover -s tests -v passed all 315 tests. The shipped offline telegram catalogs worker output passed the tailnet probe entry point with mocked HTTP and silent stdout/stderr. Docker calls were mocked, including cleanup after create, start and exec failures. The lead will check the combined service and actual image in CI.
- [branch: detached] [rev: dae7b0c2cca4] Memory: reviewed; unchanged.
- [branch: detached] [rev: dae7b0c2cca4] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: dae7b0c2cca4] Decisions: reviewed; no new decisions.
