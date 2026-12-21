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

## Heuristics

| When | Do |
|------|-----|
| Agent needs papers/web/scrape | Point at `skills/research-cli/SKILL.md` and the CLI — do not call vendor MCP servers |
| Agent needs malware family/YARA | `research-cli malpedia search` then `family` / `yara` / `bib --family` / `references --url` (guest; sample zip not on CLI) |
| Agent needs X/Twitter posts | `research-cli x search` then `x thread` (`X_AUTH_TOKEN` + `X_CT0`; never commit cookies) |
| Agent needs Telegram posts | `telegram search --peer-type channel` then keep public `telegram.has_media` hits and `telegram download` **only** `telegram.target`. Or `telegram search --download DIR --media document`. Text posts: `telegram get`. Missing cookies error names **tgstat**; missing session names **telegram**. Do not join. |
| Agent needs Telegram history/file on a known `@user` | `telegram login` once (`TELEGRAM_API_ID` + `TELEGRAM_API_HASH` + `TELEGRAM_SESSION`). Then `discover` / `history` / `download`. User account, not a bot; CLI does not join |
| CVE/exploit/PoC also | Run sploitus **and** exploitdb (EDB is the OffSec primary; Sploitus is an index) |
| Add/change a CLI command or flag | Update provider + `cli.py` + skill **Commands** (when-to-use, flags/defaults, a parseable example) + `tests/test_skill.py` in the same change, then copy `skills/research-cli/SKILL.md` to `/Users/ercin/git/github/kenopahq/skills/research-cli/` |
| Skill `version:` vs `research-cli --version` | Must match. Skill older → replace file from `raw.githubusercontent.com/ErcinDedeoglu/research-cli/main/skills/research-cli/SKILL.md`. Binary older → `--self-update` |
| Need live keys | `.env` locally; never commit it |
| Commit to `main` | Conventional commits: `feat:` minor, `fix:`/`chore:`/`docs:` patch, `feat!:` or `BREAKING CHANGE:` major (0.x major → minor). Do not hand-edit `__version__`; the release workflow owns it |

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
- JSON on stdout, errors on stderr; missing Brave/Exa/Firecrawl/Reddit/X/TGStat/Telegram keys exit 2 and name the backend (**tgstat** cookies vs **telegram** session). CLI command is `telegram …`. Sploitus, Exploit-DB, and Malpedia catalog/YARA need no key; never commit `X_AUTH_TOKEN` / `X_CT0` / `TELEGRAM_SESSION` / `TGSTAT_IDR` / `TGSTAT_SIRK`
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
- Re-add `macos-13` / `Darwin-x86_64` freeze (runner retired)
