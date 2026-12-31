# Operate the hosted Research CLI

See the [current release state and holds](../HOSTED.md) before using these
procedures. Only the disposable test below needs no deployment or provider access.

## Reproduce the branch pilot

From a clean checkout of the exact reviewed revision, with BuildKit and a local
Linux Docker engine:

```bash
sha=$(git rev-parse HEAD)
docker build -f Dockerfile.checks -t "research-checks:$sha" .
docker build --build-arg REVISION="$sha" -t "research-api:$sha" .
python3 scripts/smoke-hosted.py "research-api:$sha"
python3 -I -S scripts/bundle-hosted.py dist/research-cli-v1.tar.gz
```

Builds fetch base images and Python dependencies. The checks stage runs its
fixture suite without external networking. The smoke runs the same image twice
without publishing ports, networking, vendor keys or image pulls. It checks the
default bearer command with a temporary caller, then the private network command
with an offline catalog job and a second invocation that cannot read the result.
This proves neither HTTPS ingress nor a real upstream account.

The bundler refuses an existing output and prints the archive SHA-256. For a CI
build use the `research-cli-v1-<full commit SHA>` artifact from the successful
main Checks run or the branch pilot at that SHA. Compare the inner archive
checksum with the bundler step, not the checksum of GitHub's outer ZIP. In a
new, private directory verify the two regular entries against the pinned source:
`research-cli/SKILL.md` (0644) and `research-cli/research_cli.py` (0755).
From another directory run:

```bash
python3 -I -S "$SKILL_DIR/research_cli.py" --version
python3 -I -S "$SKILL_DIR/research_cli.py" help keys
```

`SKILL_DIR` is the absolute extracted `research-cli` directory. The two commands
are local. Do not put this copy over the native skill. For a non-Docker regression
run, use the [project tests](../../README.md#tests) with a clean home. They check
the packaged pair, not just imports from the checkout.

## Choose one access mode

Use a single instance behind a private HTTPS edge. Bound request rates, sizes,
concurrent connections and absolute read time there. Allow the [job wait and
transfer budgets](api.md#single-instance-limits). Do not log request bodies,
URLs, headers, identities, provider errors or file contents. Child processes
separate job lifetimes and environments but share a service UID.

### Private Tailscale network

Reuse the existing Tailscale-only HTTPS route to a dedicated loopback port.
In the service container, override the default command with:

```bash
python -m research_cli.hosted --bind 0.0.0.0 --port 8080 --tailnet
```

`0.0.0.0` is **inside** the isolated container only. Publish the backend only on
host `127.0.0.1`, never on a public interface. Restrict the route to authorized
tailnet peers. The backend does not verify Tailscale membership itself. Do not
use a public forwarding service, shared container network or host networking.
Retain the [container resource and privilege limits](../../compose.yaml), but
omit the registry mount and `--config`. No login proxy or Unix socket is needed.

Without a provider file the service is keyless. The operator may instead mount one
protected JSON file and add `--providers PATH`:

```bash
python -m research_cli.hosted --bind 0.0.0.0 --port 8080 --tailnet \
  --providers /run/secrets/research_providers
```

`--providers` is valid only with `--tailnet`; startup rejects it with `--config`
or without `--tailnet`. Keep the file outside Git and the image, provision it
through the operator's secret store, and use a protected parent and a read-only
mount readable by the service UID (10001 in the image). The file holds at most
1 MiB of UTF-8 JSON: one top-level field `providers`, a nonempty object whose
keys are allowed provider settings from
[config.py](../../src/research_cli/hosted/config.py). Values must be nonempty
printable strings without leading or trailing whitespace. Duplicate keys and
unknown settings fail closed at startup without echoing values. Replace the
mount and restart to rotate or revoke settings.

All tailnet callers share that configured service account/session set. Each job
still receives only the settings for its operation; clients never send provider
keys. The proxy's identity never selects a personal account. Without the file the
service uses no provider keys, accounts or sessions. For per-caller personal
accounts, use the native CLI or a caller registry.

Set `RESEARCH_API_URL` to the private HTTPS origin, set
`RESEARCH_API_AUTH=tailscale` and unset `RESEARCH_API_TOKEN`. Forward the
[invocation scope](api.md#requests) unchanged. It protects jobs and files; it
does not identify a person. The service ignores login assertions.

### Account-backed alternatives

Only these modes use a UTF-8 JSON registry at startup. Keep it outside Git and
the image; provision it through the operator's secret store. Use a protected
parent and a read-only mount readable by the service UID (10001 in the image).
File-backed Compose secrets can retain host ownership. Validate access as the
service user; do not make real secrets world-readable. Replace the mount and
restart to revoke or rotate access.

The top-level object has exactly one field, `callers`, a list of 1–256 objects
(maximum document size 1 MiB). Each requires a unique `id` of 1–64 ASCII letters,
digits, `_` or `-`, one unique identity field below and a `providers` object.
Each worker receives only the [settings for its operation](../../src/research_cli/hosted/config.py).
Public X threads and Telegram catalogs get none. Only a Telegram search with
`--media` or `--download` receives both the index and message credentials.
Leave `providers` empty for the keyless smoke. No host profile, session file,
user-supplied key or default account is used. Provision accounts separately.
Never reuse personal X, Telegram or TGStat sessions across callers.

**Standalone bearer / loopback testing.** Use `token_sha256` for the identity:
the lowercase hex SHA-256 of a distinct random token generated with
`secrets.token_urlsafe(32)`, not a password. Deliver only that caller's token via
their secret manager as `RESEARCH_API_TOKEN`. Leave `RESEARCH_API_AUTH` unset.
The client sends one bearer header. The bearer listener rejects login assertions.
Use `RESEARCH_API_URL` with an HTTPS origin; HTTP is limited to literal loopback.

The [standalone Compose example](../../compose.yaml) expects `RESEARCH_API_IMAGE`
(use an approved immutable `image@sha256:…`) and `RESEARCH_CALLERS_FILE` (absolute
host path). It binds `127.0.0.1:8787` to container TCP 8080, mounts the registry at
`/run/secrets/research_callers`, drops capabilities, uses a read-only root and
limits the service to 2 CPUs, 1 GiB memory, 128 PIDs and 512 MiB temporary space.
Use `docker compose config --quiet` to validate configuration, then on an approved
standalone host `docker compose up -d --wait`. Keep the backend private, even if a
TLS proxy is present. This example does **not** implement identity-aware ingress.

**Managed identity-aware edge.** Use a distinct tailnet principal per human,
private HTTPS and `RESEARCH_API_AUTH=tailscale` with `RESEARCH_API_TOKEN` unset.
The client sends no identity headers or second credential. Each registry entry
uses `login` instead of `token_sha256`, for example:

```json
{"callers":[{"id":"reader1","login":"reader1@example.org","providers":{}}]}
```

The platform owner must deploy the first HTTP proxy that derives the original
peer's identity, strips all supplied identity headers and writes exactly one
`Tailscale-User-Login`. Do not trust a hostname, forwarded IP, re-originated proxy
connection or shared worker identity. Deny access if the human is not identifiable.
Use a private Unix socket instead of publishing a TCP port:

```bash
python -m research_cli.hosted --config /run/secrets/research_callers \
  --tailscale-socket /run/research-edge/api.sock
```

Provide a dedicated writable 0700 directory owned by the service. Give only the
identity proxy a read-only mount of the **directory**, not the socket inode or
the registry. Match the mapped UID of the service, including on rootless Docker;
group access is insufficient for the 0600 socket. Use a fresh directory at
rollout. An unclean shutdown can leave a stale socket; never remove a live one.
Replace the TCP health check with `GET /healthz` over the private Unix socket.
Do not publish a TCP port or fall back to a common account.

## Prove readiness and monitor

1. Check `/healthz` for `200 {"ok":true}`. Run `capabilities` and `telegram catalogs`
   from the exact extracted pair through the private edge. Verify that TLS validates
   for that name and no public route or non-loopback backend port exists.
2. With `--tailnet`, check missing scope (`401`) and another invocation's job
   (`404`). Use fixtures for download isolation. If a provider file is mounted,
   check one configured provider against the approved account and one unconfigured
   provider for `missing_key`. With a registry, verify rejection
   of empty configurations and unknown callers, then use two approved test accounts
   to check distinct credentials, cross-account `404` for jobs and files, a public
   download and a partial-result warning.
3. Only for enrolled accounts, after quota approval, run the functional monitor from
   the pinned checkout with the monitor's own client environment:
   `python3 -I -S scripts/probe-hosted.py brave exa telegram`. Select only enrolled
   providers. This makes real searches. It emits only provider booleans and exits
   nonzero on failure. A successful one-hit TGStat sample can exceed the full-index
   cap. This checks the index, not the separate MTProto session.
4. Have the operator monitor liveness separately from sampled provider success,
   latency, capacity rejections and container restarts. Space probes beyond the
   search cache window and within quota. Investigate consecutive failures by
   provider. Stop promotion on identity, file or broad service failures. Do not
   record search results or auto-resubmit timed-out jobs.

## Automatic delivery and recovery

**For a normal change, push to `main`.** No special commit subject, tag,
workflow dispatch or server login is needed. The newest checked `main` tip wins.

1. [Checks](../../.github/workflows/checks.yml) runs the Docker fixture suite on
   every push and uploads the two-file skill archive. This step needs no registry
   access. The archive is not an image or a deployment receipt.
2. Once enabled, [Image](../../.github/workflows/image.yml) follows the successful
   Checks run for that exact commit. It verifies the job attempt, builds and
   smoke-tests locally, pushes the full-SHA tag, pulls its digest privately,
   logs out and [tests that digest](../../.github/scripts/test-image.sh).
   The [evidence script](../../.github/scripts/image_evidence.py) rechecks `main`
   and ties both run IDs and attempts to the commit and digest. A stale head,
   failed job or missing evidence must not result in a deployment.
3. KCD verifies `image-evidence-v1-<Image run ID>-<attempt>` for the current tip,
   pins the digest in `container-stacks` and runs the operator's Ansible play.
   The source workflows do not contact the host. Verify the deployment receipt,
   running digest and [service health](#prove-readiness-and-monitor). A successful
   upload is not proof of a running container.

### One-time enrollment

The public repository uses disposable GitHub-hosted Ubuntu runners. Do not
connect a privileged self-hosted runner. The private reusable workflow examples
under `.github/hosted-workflows/` are not active.

* Register the repository ID and both **workflow IDs** with the KCD owner.
  A run ID or pilot build is not a substitute. Set `RESEARCH_CHECKS_ID` to the
  Checks workflow ID and `RESEARCH_API_IMAGE` to the exact private repository
  pinned in [Image](../../.github/workflows/image.yml), without a tag or digest.
* Restrict the `research-image` job environment to `main`. The publisher uses
  the managed `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` names only in the
  registry step. The environment restricts this job, **not** which other jobs
  could reference repository secrets. Do not pass grants to builds, test scripts,
  clients or the service. CI for pull requests does not publish images.
* Use the [read-only registry check](../../.github/workflows/registry-check.yml)
  on `main` to check the publisher's view of the repository. It does not check
  out source, create a repository or transfer an image. An unknown result is
  not permission. The operator verifies worker access separately; a missing
  tag does not establish whether the worker can pull.
* Only after verifying the private destination and authorized access, set
  `RESEARCH_HOSTED_ENABLED` to `true`. This is a persistent switch, not a
  per-push action. Enabling it alone does not publish an image.
* [Native releases](../RELEASE.md) use manual dispatch on `main`. They are not
  part of the KCD journey and must not advance the branch during deployment.

### Recovery

* To stop publication, disable `RESEARCH_HOSTED_ENABLED` and cancel queued or
  running Image jobs. Do not assume a retry will pick up new settings. After
  restoring access, use a fresh checked push rather than retrying a publish job
  from an earlier configuration.
* Preserve the previous working digest, compatible registry configuration, prior
  skill pair and native install. If a rollout fails, stop new traffic, restore the
  prior digest and configuration through the operator, then repeat readiness and
  verify the receipt. Fix or revert the source through the same review chain.
  No job store survives replacement. Never replay requests without user intent.
* Switch the existing shared skill only with explicit approval. Hand off the pin,
  both file paths, SHA-256 hashes, modes and test evidence. Reconcile native install
  and version instructions together; never mix the two client generations. On
  failure restore the previous pair and native instructions. Retire native builds
  and updater support only after a successful private migration, user acceptance,
  compatibility review and a tested rollback.
