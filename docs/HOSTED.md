# Hosted Research CLI

**Private service, separate from native releases.** Research CLI maintainers own the service,
the client pair and their compatibility tests. The hosted version moves provider
code, dependencies and configuration to one private service. Users need only
Python 3.11+ and the two files from the same revision. The native CLI remains the
default and the fallback. There is no public Research endpoint.

Push to `main` normally. [Checks](../.github/workflows/checks.yml) tests the API
and packages the two-file client. After one-time enrollment, [Image](../.github/workflows/image.yml)
publishes a tested private digest for that same commit. KCD updates the pin in
`container-stacks` and runs Ansible. No branch promotion, special commit message
or manual server command is required. The [branch pilot](../.github/workflows/hosted-pilot.yml)
can test a build but cannot deploy it.

For [private Tailscale access](HOSTED/operations.md#private-tailscale-network),
use the existing HTTPS edge. There is no second sign-in. The operator may mount
one protected provider JSON file and start the service with `--tailnet --providers PATH`.
Then all tailnet callers share that service account/session set, and each job
still receives only the settings its operation needs. Without the file the service
is keyless: `research-cli telegram catalogs` works, and commands that need an
account return `missing_key`. The proxy's identity never selects a personal account.
Clients never send provider keys.

The operator manages [delivery and recovery](HOSTED/operations.md#automatic-delivery-and-recovery),
including enrollment, private routing and image access. A successful build alone
does not establish live service health. Switching the shared skill is a separate decision.

* [Try the client](../skills/research-api/SKILL.md) — local help, connection modes,
  examples, file handling and exit codes.
* [API contract](HOSTED/api.md) — commands, job lifecycle, caller boundaries and limits.
* [Operator guide](HOSTED/operations.md) — reproduce the pilot, configure access,
  verify the deployed digest and roll back.
