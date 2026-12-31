# Hosted Research CLI

**Private service, separate from native releases.** Research CLI maintainers own the service,
the client pair and their compatibility tests. The hosted version moves provider
code, dependencies and configuration to one private service. Users need only
Python 3.11+ and the two files from the same revision. The native CLI remains the
default and the fallback. There is no public Research endpoint.

The [pilot workflow](../.github/workflows/hosted-pilot.yml) runs only on pushes
to `feat/hosted-research-api`. It builds and tests locally on a disposable Ubuntu
runner, then uploads a seven-day skill archive for repository readers. It does
not publish an image, deploy a service, release native binaries or install a skill.

For [private Tailscale access](HOSTED/operations.md#private-tailscale-network),
use the existing HTTPS edge. There is no second sign-in. This mode has **no
provider credentials**: try `research-cli telegram catalogs`. Commands that need
an account still require the native CLI or a separately configured service.
The proxy's identity never selects a personal account.

The [hosted release path](HOSTED/operations.md#publication-and-recovery-separate-authorization)
is opt-in. The infrastructure owners manage the private route, image grants,
monitoring and recovery. Switching the shared skill is a separate decision.

* [Try the client](../skills/research-api/SKILL.md) — local help, connection modes,
  examples, file handling and exit codes.
* [API contract](HOSTED/api.md) — commands, job lifecycle, caller boundaries and limits.
* [Operator guide](HOSTED/operations.md) — reproduce the pilot, configure access,
  verify the service, hand off a digest and roll back.
