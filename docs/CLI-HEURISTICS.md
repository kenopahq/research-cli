## Heuristics

| When | Do |
|------|-----|
| Agent needs papers/web/scrape | Point at `skills/research-cli/SKILL.md` and the CLI — do not call vendor MCP servers |
| Agent needs malware family/YARA | `research-cli malpedia search` then `family` / `yara` / `bib --family` / `references --url` (guest; sample zip not on CLI) |
| Agent needs X/Twitter posts | `research-cli x search` (`X_AUTH_TOKEN` + `X_CT0`; never commit cookies) then `x thread` (public FxTwitter API, no key) |
| Agent needs Telegram posts | `telegram search --peer-type channel` then keep public `telegram.has_media` hits and `telegram download` **only** `telegram.target`. Or `telegram search --download DIR --media document`. Text posts: `telegram get`. Missing cookies error names **tgstat**; missing session names **telegram**. Do not join. |
| Agent needs Telegram history/file on a known `@user` | `telegram login` once (`TELEGRAM_API_ID` + `TELEGRAM_API_HASH` + `TELEGRAM_SESSION`). Then `discover` / `history` / `download`. User account, not a bot; CLI does not join |
| CVE/exploit/PoC also | Run sploitus **and** exploitdb (EDB is the OffSec primary; Sploitus is an index) |
| Add/change a CLI command or flag | Update provider + `cli.py` + skill **Commands** (when-to-use, flags/defaults, a parseable example) + `tests/test_skill.py` in the same change, then copy `skills/research-cli/SKILL.md` to `/Users/ercin/git/github/kenopahq/skills/research-cli/` |
| Skill `version:` vs `research-cli --version` | Must match. Skill older → replace file from `raw.githubusercontent.com/ErcinDedeoglu/research-cli/main/skills/research-cli/SKILL.md`. Binary older → `--self-update` |
| Need live keys | `.env` locally; never commit it |
| Commit to `main` | Conventional commits: `feat:` minor, `fix:`/`chore:`/`docs:` patch, `feat!:` or `BREAKING CHANGE:` major (0.x major → minor). Do not hand-edit `__version__`; the release workflow owns it |
