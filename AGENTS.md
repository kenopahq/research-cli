<!-- FOR AI AGENTS - Human readability is a side effect, not a goal -->
<!-- Last updated: 2026-12-21 | Last verified: 2026-12-21 -->

# AGENTS.md

**This repo** is an agent-facing **research CLI**. It calls **BGPT, Brave Search, Exa, Firecrawl, Reddit, Sploitus, Exploit-DB, Malpedia, X, and TGStat over HTTP REST**, and **Telegram as a user MTProto client via Telethon** for history/download (not Bot API, not MCP). Agents run **`telegram search`** (TGStat cookies) and **`telegram download`** (Telegram session); errors name **tgstat** vs **telegram**. Agents use the CLI via the skill; coding agents change code here.

**Playbook for running research:** [`skills/research-cli/SKILL.md`](skills/research-cli/SKILL.md) — commands, env keys, when-to-use. Do not copy that into this file.

**Precedence:** nearest `AGENTS.md` wins. Explicit user prompts override files.

## Chain

- Up: (root)
- Down: `src/research_cli/AGENTS.md`
- Down: `tests/AGENTS.md`
- Down: `memory/AGENTS.md`

## Commands (verified)

| Task | Command | ~Time |
|------|---------|-------|
| Install | `pip install -e .` | ~5s |
| Help | `python -m research_cli --help` | <1s |
| Tests | `pip install -e .` then `PYTHONPATH=src python -m unittest discover -s tests -v` | ~2s |
| Skill alignment | `PYTHONPATH=src python -m unittest tests.test_skill -v` | <1s |
| Zipapp | `bash scripts/build-zipapp.sh dist` | ~1s |
| Self-update (source/pip) | `python -m research_cli --self-update` | <1s |
| Next SemVer | `python scripts/semver.py next` | <1s |
| Agent kit | `tooling/agent-kit/check.sh` | n/a |

After install, `research-cli` is the same entry as `python -m research_cli`. Keys: process env, else `~/.config/research-cli/env` (loaded by the CLI). Repo `.env` is gitignored and is **not** auto-loaded; copy `.env.example` into the config file or export it.

## Pointers

| Need | Read |
|------|------|
| File map + golden samples | [`docs/FILE-MAP.md`](docs/FILE-MAP.md) |
| Release lifecycle, SemVer, artifacts | [`docs/RELEASE.md`](docs/RELEASE.md) |
| Terminology | [`docs/TERMINOLOGY.md`](docs/TERMINOLOGY.md) |
| Quality / Growth | `docs/QUALITY.md` / `docs/GROWTH.md` |
| Repository knowledge | `memory/AGENTS.md` → `memory/MEMORY.md`; templates `memory/templates/` |
| Specs | `openspec/specs/`, `openspec/changes/` |
| Provider selection, CLI changes, skill sync and commits | [CLI heuristics](docs/CLI-HEURISTICS.md) |

## MUST

Git pre-commit and prepare-commit-msg enforce MUST 1 and K3; `--no-verify` does not skip the chain gate.

1. A folder at the crowd threshold (8) has its own `AGENTS.md`; `## Chain` links up and down.
2. See K3 in the standing rules.
3. Capture daily evidence (`memory/AGENTS.md`); distill LESSONS/DECISIONS/MEMORY before handoff.
4. Read `docs/GROWTH.md` before adding a root-level folder.

## Boundaries

### Always
- Keep `skills/research-cli/SKILL.md` aligned with `build_parser()` and `keys.py`. Install steps live in `skills/research-cli/INSTALL.md` (skill links the raw GitHub URL — agents with no binary) and `research-cli help install` (same body). Key setup lives in `research-cli help keys`.
- Run `PYTHONPATH=src python -m unittest discover -s tests -v` after CLI/skill changes (Telethon must be installed: `pip install -e .`)
- JSON on stdout, errors on stderr; missing Brave/Exa/Firecrawl/Reddit/X (`x search`)/TGStat/Telegram keys exit 2 and name the backend (**tgstat** cookies vs **telegram** session). CLI command is `telegram …`. `x thread`, Sploitus, Exploit-DB, and Malpedia catalog/YARA need no key; never commit `X_AUTH_TOKEN` / `X_CT0` / `TELEGRAM_SESSION` / `TGSTAT_IDR` / `TGSTAT_SIRK`
- Conventional commits on `main`; leave `__version__` to the release workflow
- Publish with `gh release create <tag> --verify-tag` (tag is created in the `version` job)

### Ask first
- New vendor SDKs or wrapping remaining MCP tools (crawl, interact, monitors, Brave images/video, Exa agent)
- Publishing to PyPI

### Never
- Speak MCP protocol or wrap these vendors as an MCP server
- Put the skill under `.grok/`
- Commit `.env`, API keys, or fixture-server base URLs as production defaults
- Re-implement request builders inside tests (drive shipped functions)
- Hand-edit `__version__` on `main`, or `gh release create --target vX.Y.Z` (invalid `target_commitish`)
- Re-add retired macOS runners (`macos-13`, `macos-14`) or the `Darwin-x86_64` freeze

<!-- agent-kit:rules:begin -->
The standing rules are in `tooling/agent-kit/rules.jsonl` (the kit's) and `tooling/agent-kit/repo-rules.jsonl` (this repository's): read both and follow every rule. This repository's agent maintains the second: it records the person's standing wishes there at once (K11). Foundry's reviewed path may change it too. Skills: `.agents/skills/INDEX.md`.
<!-- agent-kit:rules:end -->
