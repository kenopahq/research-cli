# Quality contract

Stub from the mechanical kit installer. Complete the `agent-kit` quality phase to replace this file with a repository-specific contract and checker. Full setup is incomplete until then; an explicit kit-only run may leave it pending. Until then:

- Root AGENTS.md hard maximum: 80 lines of its own text (the kit's standing-rules pointer block is excluded from host caps; the kit budget measures the effective rule lines in the two JSONL files). Split-review: 60.
- `memory/MEMORY.md` hard maximum: 200 lines / 25 KB.
- One concern per file. Names state domain + role.
- Pointers over duplicated prose.
- A claim is true when a command exits green.
- Do not restate linter-enforced rules here.

Agent-file growth (nested AGENTS.md, domain lessons, path-scoped rules): `docs/GROWTH.md`.
Quality contract: `docs/QUALITY.md` — read before structural changes.

Boundary: this stub is not a gate. `agent-kit` owns both the real quality contract with `.githooks/check-quality.sh` and the operating-file kit with `tooling/agent-kit/check.sh` and the chain gate. The focused checkers share a dispatcher; neither replaces the other. The OpenCode plugin is optional and is not this contract. What was installed, and whether that plugin is active: `tooling/agent-kit/INSTALL.md`.
