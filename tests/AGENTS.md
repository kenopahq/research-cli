# AGENTS.md — tests

## Chain

- Up: `../AGENTS.md`
- Down: (none)

## Rules

- Run: `PYTHONPATH=src python -m unittest discover -s tests -v` (after `pip install -e .`; Telethon required).
- Drive shipped functions; never re-implement request builders inside tests.
- HTTP goes through `fixtures.py` (path-routed JSON, local server), never live vendors; no fixture base URL becomes a production default.
- `test_skill.py` keeps the skill aligned with `build_parser()` and `keys.py`: every leaf command has a parseable example.
