# AGENTS.md — src/research_cli

## Chain

- Up: `../../AGENTS.md`
- Down: `hosted/AGENTS.md`
- Down: `providers/AGENTS.md`

## Rules

- CLI wiring follows `cli.py`: shared `--base-url`/`--timeout`, leaf subparser, `_dispatch`.
- JSON on stdout, errors on stderr; a missing key exits 2 and names the backend (`keys.py`, **tgstat** vs **telegram**).
- A CLI command or flag change updates the provider, `cli.py`, `skills/research-cli/SKILL.md` and `tests/test_skill.py` together; skill vs `--help` disagreeing means both are wrong until `test_skill` is green.
- `help install` body stays identical to `skills/research-cli/INSTALL.md`.
- `update.py` `asset_name()` stays in lockstep with `.github/workflows/release.yml` artifact names.
- `__init__.py` `__version__` is owned by the release workflow; never hand-edit it.
