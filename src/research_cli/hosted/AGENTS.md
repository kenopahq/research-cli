# Hosted Research API

## Chain

- Up: `../AGENTS.md`
- Down: (none)

## Boundaries

- Reuse the native parser and adapters without invoking native startup, profile
  discovery or self-update. Require explicit provider, argument and origin rules.
- Keep identities, credentials, jobs, files and cache entries caller-scoped.
  Test both authorization modes with synthetic callers. Never log query data.
- For a v1 command change, update the paired client, examples, compatibility tests
  and [API contract](../../../docs/HOSTED/api.md) together. Verify the isolated
  archive and review the runtime and checks-only Docker allowlists.
