# Hosted Research CLI

**2026-12-30 · Branch pilot only.** Research CLI maintainers own the service,
the client pair and their compatibility tests. The hosted version moves provider
code, dependencies and configuration to one private service. Users need only
Python 3.11+ and the two files from the same revision. The native CLI remains the
default and the fallback. There is no public Research endpoint.

The [pilot workflow](../.github/workflows/hosted-pilot.yml) runs only on pushes
to `feat/hosted-research-api`. It builds and tests locally on a disposable Ubuntu
runner, then uploads a seven-day skill archive for repository readers. It does
not publish an image, deploy a service, release native binaries or install a skill.

**Hold:** the infrastructure owners must approve an eligible host, a private route
that preserves each user's identity, a publication path, monitoring and recovery.
Shared workers cannot stand in for individual users. The shared skill owner needs
an explicit cutover decision and a verified pair. A successful container smoke
does not satisfy these requirements.

* [Try the client](../skills/research-api/SKILL.md) — local help, connection modes,
  examples, file handling and exit codes.
* [API contract](HOSTED/api.md) — commands, job lifecycle, caller boundaries and limits.
* [Operator guide](HOSTED/operations.md) — reproduce the pilot, configure access,
  verify the service, hand off a digest and roll back.
