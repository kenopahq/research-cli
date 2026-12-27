# Terminology

<!-- Moved verbatim from AGENTS.md; AGENTS.md links here. -->

| Term | Means |
|------|-------|
| Skill | `skills/research-cli/SKILL.md` — how agents **run** the CLI |
| Provider | One backend: bgpt, brave, exa, firecrawl, reddit, sploitus, exploitdb, malpedia, x, tgstat, telegram. CLI command for Telegram is always `telegram`; JSON/errors still name tgstat vs telegram |
| `--base-url` | Override API origin (fixture tests), not a vendor path |
| `--live` | Firecrawl scrape `maxAge=0` |
| `--self-update` | Foreground GitHub latest-release replace (always download matching asset) |
| `help install` | Same body as `skills/research-cli/INSTALL.md`; skill points at the raw GitHub URL so a missing binary is not a deadlock |
| `help keys` | Provider env-key/cookie file, key table, missing-key behavior (not in the skill body) |
| Background update | After each invocation (including `--version`/`--help`/parse errors), frozen/zipapp spawn detached `--self-update` (waits for parent exit; does not block stdout). Spawn sets `PYINSTALLER_RESET_ENVIRONMENT=1` so onefile children unpack independently (PyInstaller ≥ 6.9). Before replacing the onefile binary, the updater waits until no other process has it open (avoids PyInstaller `zlib` tear if you run `--version` again mid-update). Background skips the asset download when `/releases/latest` is not newer than the running version; explicit `--self-update` still force-replaces. `--self-update` itself does not respawn. Failures append to `~/.cache/research-cli/update.log` |
| `RESEARCH_CLI_NO_UPDATE` | Disables the post-command spawn; `--self-update` still runs |
| llm-context | Brave `GET /res/v1/llm/context` — page chunks, not titles-only |
| papers | Firecrawl research index (`/v2/search/research/papers`), not BGPT |
| sploitus | Guest site: SPA `POST /search` + HTML hubs (`/exploit`, `/cve`, `/product`, `/latest`) |
| malpedia | Fraunhofer FKIE malware catalog: guest `GET /api/find|get|list|yara|bib|misp|references`; bulk `yara-dump` / `yara-after`; sample zip not on CLI |
| exploitdb | Guest DataTables: `GET /search` with `X-Requested-With: XMLHttpRequest`; hubs `/exploits/{id}`, `/raw/{id}`, GHDB, papers, shellcodes |
| x | Search: logged-in X web GraphQL `GET /i/api/graphql/{queryId}/SearchTimeline`; cookies `auth_token`+`ct0`; generated `x-client-transaction-id`; homepage+ondemand+main.js cached ~1h under `RESEARCH_CLI_CACHE_DIR`. Content: public `api.fxtwitter.com/2/conversation/{id}` (no auth) for tweet threads/replies |
| tgstat | Backend for `telegram search`: logged-in tgstat.com Premium-search `GET /search` CSRF + `POST /search/list`; cookies `TGSTAT_IDR`/`TGSTAT_SIRK`; 20/page, cap 1000. Errors name **tgstat**. |
| telegram | CLI: `telegram search` (TGStat cookies) and `telegram get`/`download`/`history` (Telethon user session). Errors name tgstat vs telegram. Does not join chats |
| SemVer | `src/research_cli/__init__.py` `__version__`; skill frontmatter `version:` must match; tags `vMAJOR.MINOR.PATCH`; `python scripts/semver.py next` |
