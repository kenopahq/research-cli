# 2026-12-31 — provider-config

## Context c5e038607549

<!-- agent-kit:context:begin -->
Branch: detached
Revision: c5e0386075496c1c7466924cfb8d7905a97696d2
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: detached] [rev: c5e038607549] At c5e0386 in worktree provider-config, added load_providers for one protected service-level provider JSON file and --providers PATH for --tailnet only. Server accepts providers only in tailnet mode and builds Caller(owner, '', providers) so Caller.keys_for keeps per-operation filtering. Bearer/trusted-ingress, scope isolation, shared admission and keyless startup stay unchanged.
- [branch: detached] [rev: c5e038607549] Focused tests cover valid loading, bad schemas, unknown keys, empty/whitespace/nonprintable values, duplicate keys, oversize and non-UTF-8 files, providers rejected outside tailnet mode, tailnet brave/exa/telegram filtering, cross-scope 404, missing-scope 401, and no value leak in responses/logs. CLI fails closed without echoing values.
- [branch: detached] [rev: c5e038607549] With isolated HOME/TMPDIR and PYTHONPATH=src, /tmp/rc-venv/bin/python -B passed all 21 test_hosted_api tests (exit 0) and the full 350-test suite (exit 0). Docs and skills/research-api/SKILL.md now state the optional provider file, shared service-level settings and keyless default. No live provider, Vault, registry or network calls were made.
- [branch: detached] [rev: c5e038607549] Memory: reviewed; unchanged.
- [branch: detached] [rev: c5e038607549] Lessons: reviewed; no new lessons.
- [branch: detached] [rev: c5e038607549] Decisions: reviewed; no new decisions.

## Context be39c9339368

<!-- agent-kit:context:begin -->
Branch: main
Revision: be39c93393684b3faa925bc23d6653f702689ea3
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: be39c9339368] Updated client help text to describe optional operator-managed provider credentials on the server, no provider keys sent by the client, and missing_key when the server is keyless.
- [branch: main] [rev: be39c9339368] Memory: reviewed; unchanged.
- [branch: main] [rev: be39c9339368] Lessons: reviewed; no new lessons.
- [branch: main] [rev: be39c9339368] Decisions: reviewed; no new decisions.
