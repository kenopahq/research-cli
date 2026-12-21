# AGENTS.md — src/research_cli/providers

## Chain

- Up: `../AGENTS.md`
- Down: (none)

## Rules

- One module per backend. Golden sample: `brave.py` — `build_*_request` + `parse_*` + `execute_json`.
- New HTTP path: injectable `transport`; tests assert method, host/path, auth header and parsed fields.
- Stdlib HTTP only (`../http.py`); adding a Python dependency or vendor SDK is Ask first.
- Never speak MCP or wrap a vendor as an MCP server.
- `telegram.py` is a Telethon user client (not Bot API) and never joins chats.
