# Research API v1

Use the [paired client](../../skills/research-api/research_cli.py) for normal use.
This contract describes what crosses the private edge. Use one HTTPS origin; no
redirects, cookies, caller-selected identity, proxy variables or provider keys.
See [access modes](operations.md#choose-one-access-mode) for the trust boundary.

## Requests

| Request | Successful reply |
| --- | --- |
| `GET /healthz` | `200 {"ok":true}`. Liveness only. No account or provider checks. |
| `GET /v1/capabilities` | `200` with `api: "v1"`, `commands` by provider and `deadline_seconds`. Not a promise that a caller has credentials. |
| `POST /v1/jobs` | `202` with an `id` and `status`. A cache hit can already be `succeeded`. |
| `GET /v1/jobs/{id}?wait=10` | `200` with the latest snapshot. Omit `wait` for an immediate read. Only integer seconds 0–10 are accepted. |
| `GET /v1/files/{file_id}` | `200 application/octet-stream` with the exact bytes and `Content-Length`. |

With a caller registry, every `/v1` route requires that caller's authentication.
With `--tailnet`, the private network controls access, not an HTTP login. Health
and capabilities need no headers. With `--tailnet`, the operator may load one
service-level provider file at startup. All invocations then share those configured
provider settings, and each job receives only the settings its operation needs.
Without that file the service is keyless. Clients never send provider keys.
The paired client generates a random 32-byte
value per invocation and sends it as `X-Research-Scope` on submission, waits and
downloads. Keep it private, out of logs and URLs. Supply exactly one value of 64
lowercase hex digits; a missing or invalid scope on a job or file request gives
`401`. `Authorization` is rejected. No scope or login header selects an account.

Every lookup belongs to its original caller or invocation. Job and file IDs are
opaque 32-character lowercase hex strings, not credentials. Unknown, expired and
other owners' IDs all give `404`. Responses are `no-store`.

Post UTF-8 `application/json` with a single `Content-Length`, no content/transfer
encoding and no extra keys. Limit: 32 KiB, 2–96 nonempty printable arguments,
at most 4,096 characters each. Use the provider and operation first, for example:

```json
{"argv":["brave","search","rail timetable standards","--count","5"]}
```

Follow the returned ID until the job leaves `queued` or `running`. A `succeeded`
snapshot contains `result` (the provider JSON) and a boolean `partial`. A `failed`
snapshot contains `error` with a stable `code` and a sanitized `message`. Failed
jobs still return HTTP 200 on lookup. Check `status`, not just the HTTP code.
Do not blindly replay a submission on connection loss: the job may already exist.

Malformed commands return `400`; invalid authentication `401`; oversized bodies
`413`; wrong media type `415`. On `429 busy`, respect `Retry-After` and back off.
The client writes the result, not the job envelope, to stdout. A partial result
warns on stderr and exits 0. Bad usage, authentication or `missing_key` exits 2;
other errors, including `timed_out` and failed saves, exit 1.

## Command and file boundaries

The [dispatcher](../../src/research_cli/hosted/dispatch.py) permits selected native
BGPT, Brave, Exa, Firecrawl (including papers), Reddit, X and Telegram operations.
Use the [examples](../../skills/research-api/SKILL.md#choose-commands) and
`capabilities` for the supported subset. It does not expose a shell or the native
entry point. No login, account export, private chat/history, local feedback,
self-update, base URL override, arbitrary file path or other native provider is
accepted. Use only public, authorized material. Queries, URLs and flags reach the
service and may reach providers. Keep secrets and personal paths out of them.

The client removes `-o`/`--output`. For a Telegram search, `--download DIR`
becomes `--download @files`. A successful export or direct download has a `path`
object with `file_id`, `name` and `size`; for search, the same object is at
`results[].telegram.download.path`. The client fetches just those requested
slots, checks sizes, saves with private permissions and replaces each object
with the local absolute path. Other provider JSON is inert. Files need a POSIX
filesystem with no-follow directory access and hard links; existing files are
not replaced. Treat downloads as untrusted. Windows supports text results only.

Hosted Telegram exports are workbooks built from eligible public search hits,
not copies of the provider's unrestricted spreadsheet. Expect the hosted column
layout, up to 1,000 indexed posts before filtering, and a warning if truncated.
TGStat index credentials and Telegram public-message sessions are distinct.

## Single-instance limits

* 32 simultaneous HTTP handlers; 4 provider workers and 32 waiting jobs. A caller
  may have 2 running jobs, at most 1 of them Telegram, and 60 accepted submissions
  per rolling minute including cache hits. With `--tailnet`, all invocations share
  these caller limits and any configured service-level provider settings, but never
  share cached results. These are not billing quotas.
* 120 seconds per job including queue time. `--timeout` bounds individual calls
  within that budget. The client allows 150 seconds for network work.
* 8 MiB compact JSON and 25 MiB files per job. Results and files expire together
  after 15 minutes or earlier under FIFO pressure (256 completed jobs, 128 MiB of
  JSON and file bytes). Fetch files promptly.
* For 30 seconds, the last 32 completions can supply small (≤256 KiB), complete,
  file-free plain Brave, Exa and Firecrawl searches. Keys include the caller,
  exact arguments and provider settings. A hit gets a new ID but does not refresh
  the original cache window. No cache for enrichment, failures or partial results.

Jobs and files are in memory. Restarting loses them. Do not run interchangeable
replicas without redesigning job ownership, retention and account serialization.
Keep `/v1` backward compatible; use a new version for breaking changes.
