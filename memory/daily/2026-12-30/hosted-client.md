# 2026-12-30 — hosted-client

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

- [branch: detached] [rev: 0bff2955de74] Started the independent hosted client in a clean linked checkout at 0bff2955. The native CLI imports from this worktree. Scope: two standalone skill files and synthetic client tests. The lead owns integration.
- [branch: detached] [rev: 0bff2955de74] Test first: tests.test_hosted_client.HostedClientTests.test_send_only_native_argv_and_poll_one_job exited 1 before implementation. The isolated copy failed because skills/research-api/SKILL.md did not yet exist.
- [branch: detached] [rev: 0bff2955de74] Built the paired, generic research-cli skill and executable stdlib API v1 client. HTTP stays on one origin without proxies or redirects. Default bearer auth and explicit HTTPS-only Tailscale auth are exclusive. Synthetic tests first failed on missing auth separation and capability compatibility, then passed after implementation. File results are limited to requested Telegram slots, bounded and published with no-clobber links and rollback. Windows text-only limitation documented. Offline verification under isolated Python 3.14.4: python -m unittest tests.test_hosted_client -v (18 passed, 14.695s) and tests.test_skill -v (8 passed, 0.086s), both exit 0. A two-file copy loaded with -I -S without the repo, site-packages, Telethon or native CLI. Parsed Python 3.11 grammar; native parser accepted 26 examples. HTTPS header checks substituted a loopback socket. No live vendors, deployment, actual ingress or Windows run. The lead owns full integration.
- [branch: detached] [rev: 0bff2955de74] Memory: reviewed; unchanged.
- [branch: detached] [rev: 0bff2955de74] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: 0bff2955de74] Decisions: reviewed; no new decisions.
