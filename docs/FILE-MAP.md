# File Map

<!-- Moved verbatim from AGENTS.md; AGENTS.md links here. -->

```
src/research_cli/cli.py              → argparse + dispatch; `help install` body matches `skills/research-cli/INSTALL.md`; `help keys` is the env-key/cookie table
src/research_cli/feedback.py         → isolated, keyless local preview; runner setup and recovery in `docs/FEEDBACK.md`
src/research_cli/update.py           → GitHub Releases self-update (frozen/zipapp)
src/research_cli/http.py             → HttpRequest/Response, urllib transport; frozen SSL uses certifi or OS CA bundle
src/research_cli/keys.py             → env keys / MissingKeyError
src/research_cli/providers/bgpt.py   → POST /api/mcp-search
src/research_cli/providers/brave.py  → GET web/search, GET llm/context
src/research_cli/providers/exa.py    → POST /search, POST /contents
src/research_cli/providers/firecrawl.py → scrape, search, map
src/research_cli/providers/firecrawl_papers.py → papers search/inspect/read/related
src/research_cli/providers/reddit.py     → POST /api/v1/access_token, GET /search, GET /comments/{id}, GET /r/{sub}/{sort}
src/research_cli/providers/sploitus.py   → POST /search; GET /autocomplete; GET /exploit?id=; GET /cve/{id}; GET /product/{slug}[/page/N]; GET /latest[/page/N]; GET /
src/research_cli/providers/exploitdb.py  → GET /search, GET /, GET /papers, GET /shellcodes, GET /google-hacking-database (XHR JSON); GET /exploits/{id}, /docs/{id}, /shellcodes/{id}, /ghdb/{id}, /raw/{id}, /download/{id}; GET /authors-ajax; GET /api/authorid/{id}
src/research_cli/providers/malpedia.py   → guest GET /api/find|get|list (family, actor, yara, bib, misp, references, version); yara tlp/auto/after dumps; family yara zip. Sample zip helpers exist in-module, not CLI-wired.
src/research_cli/providers/x.py          → GraphQL SearchTimeline (cookie auth + generated x-client-transaction-id; ~1h origin-keyed bootstrap cache under RESEARCH_CLI_CACHE_DIR) and no-auth threads/replies via api.fxtwitter.com /2/conversation
src/research_cli/providers/x_transaction.py → homepage SVG + ondemand.s.js tid generator (stdlib)
src/research_cli/providers/tgstat.py     → GET /search CSRF; POST /search/list (20/page, cap 1000); POST /search/mentions-chart; POST /search/export/xls; POST /search sources; catalogs; cookies TGSTAT_IDR/SIRK; download is Telegram session
src/research_cli/providers/telegram.py   → Telethon user MTProto (not Bot API): contacts.search, getHistory, resolveUsername, checkChatInvite peek, get one message, download_media. No searchGlobal/searchPosts. Does not join.
skills/research-cli/SKILL.md         → agent playbook (not under .grok/; copy to kenopahq/skills/research-cli on change)
skills/research-cli/INSTALL.md       → install without the binary (raw GitHub URL from the skill); keep in lockstep with `help install`
tests/test_skill.py                  → skill ↔ CLI parser/keys alignment
tests/test_feedback.py               → synthetic preview, process isolation, skip cases and result contract
tests/test_tgstat.py                 → Premium-search CSRF/list parse, telegram.target, fetch_files
tests/test_telegram.py               → Telethon FakeClient: parse, get, download, resolve peek, no join
tests/test_providers.py              → injectable HTTP: method/path/auth/parse
tests/test_cli.py                    → --help, missing keys, fixture-server CLI
tests/test_update.py                 → version compare, assets, replace, background spawn, --self-update
tests/test_semver.py                 → conventional-commit bump rules and git tag next-version
tests/fixtures.py                    → fixture JSON + local HTTP server
.env.example                         → placeholder keys
.github/workflows/ci.yml             → unittest on Python 3.11/3.12
.github/workflows/checks.yml         → main push: Docker fixture tests and the two-file hosted client archive
.github/workflows/image.yml          → checked main tip: publish and test a private digest, then upload KCD evidence
.github/workflows/registry-check.yml → manual enrollment check: repository privacy and publisher access, no image transfer
.github/workflows/release.yml        → manual native release on main: test, SemVer bump/tag, zipapp, freeze and GitHub Release
requirements-freeze.txt              → pinned PyInstaller + Telethon for the freeze job
scripts/semver.py                    → next/apply MAJOR.MINOR.PATCH from v* tags + conventional commits
scripts/build-zipapp.sh              → zipapp with vendored Telethon (`research-cli.pyz`)
```

## Golden Samples

| For | Reference | Key patterns |
|-----|-----------|--------------|
| New HTTP operation | `src/research_cli/providers/brave.py` | `build_*_request` + `parse_*` + `execute_json` |
| CLI wiring | `src/research_cli/cli.py` | shared `--base-url`/`--timeout`, leaf subparser, `_dispatch` |
| Skill stay-in-sync | `tests/test_skill.py` | examples must `parse_args`; every leaf command has an example |
| Fixture HTTP | `tests/fixtures.py` | path-routed JSON, not live vendors |
| Deliver the API | [Hosted operations](HOSTED/operations.md#automatic-delivery-and-recovery) | Push `main`; KCD selects the current tested digest for `container-stacks` and Ansible |
| Cut a native release | `.github/workflows/release.yml` + `scripts/semver.py` | dispatch on `main`; workflow owns `__version__`, tag, freeze, `gh release create --verify-tag` |
