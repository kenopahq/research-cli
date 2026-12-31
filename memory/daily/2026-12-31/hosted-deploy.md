# 2026-12-31 — hosted-deploy

## Context dae7b0c2cca4

<!-- agent-kit:context:begin -->
Branch: feat/hosted-research-api
Revision: dae7b0c2cca48ba4cb0d4bdd03c42d3427e32634
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] User requested deployment on the named private H1 Tailscale origin. No shared skill cutover, native release, personal provider enrollment or public ingress. Production preflight on dae7b0c2: the client resolver did not resolve the requested hostname. The active Tailscale service forwards port 443 to the existing shared TLS edge. The current unprivileged user has no operator Docker context. Sent the infrastructure owner work 31a3988e-c9bd-45e3-8713-df5b7b7de706. H1 identity and image scouts are checking the required private socket and operator handoff. No production mutation.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] At dae7b0c2 the actual service in managed mode on a private 0600 socket passed anonymous and unmapped denials, two synthetic callers with distinct keyless catalog jobs and cross-caller 404 in both directions. SIGTERM removed the socket and the private test emitted no service logs. This did not test a real edge. The infrastructure owners confirmed a dedicated identity-aware endpoint and a separate service registration are missing. The delivery interface accepts owner-managed Checks and Image on current main with linked digest evidence. Builder h1-ci prepares an unpushed, opt-in GitHub-hosted CI candidate with explicit hosted-only deploy commits to avoid a native release. A separate reviewer must verify privilege and trigger boundaries before promotion. No permission inferred for a native release, registry secrets or new SDKs.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] The user chose the existing private Tailscale network path. This replaces the per-login socket proposal for this deployment. No new sign-in, node, SDK, personal credential loading or shared account. Builder briefs based on dae7b0c2: h1-network adds explicit keyless --tailnet, bounded shared admission and isolated invocation scopes in client and server. h1-image-probe extends the offline runtime smoke for the exact command and scope contract. h1-ci corrects the isolated publisher to pull a private digest before logout, without credentials during smoke. Independent reviewers must check the final commits and the lead must verify the combined branch, bundle and image. No worker may publish or act on a host.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] User selected “Go with MAIN” for the reviewed hosted changes, main-only environment and private image with the managed grant. No native release or skill cutover. The publishing environment was absent. The GitHub API created it with custom restrictions and returned exactly one branch rule, main, no tags. No secrets or refs were changed. Use distinct environment-only names to avoid falling back to existing repository secrets. Publication remains off until the private destination and scoped push and pull grants are confirmed.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] The two deployment owners agreed on a host-loopback backend behind the existing private HTTPS edge. A managed registry writer currently supports repository credentials only, not the environment-only binding. Publication must stay off without a verified private destination and scoped grants. Reviewer h1-publisher-review checks af7a7656 against dae7b0c2 for trigger, evidence, credentials, private digest and release compatibility. Reviewer h1-access-review checks the network-only change and a1cab167 smoke against the same pilot for ownership, limits, HTTPS client and hardening. Independent local runs passed 22 publisher and 14 image cases.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] At f4d15272: 57 network, client, scheduler and end-to-end cases passed independently. The bundled pair has SHA-256 58a06df9d5aba3c18dc4bc33f647cb5d80efe82462af33b33b62abfd24d05081. Verified its regular files, bytes and modes, then ran two concurrent isolated Python processes through local certificate-verified HTTPS to the actual --tailnet entry point with the same proxy assertion. Both catalog jobs worked. Owner reads 200, other scope 404, missing scope 401 both ways. A missing provider key exited 2. Shutdown returned 0 without service output. This did not test a live edge or registry.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] Independent reviewers returned SHIP on publisher af7a7656 and network f4d15272 with image smoke a1cab167. Integrated those three exact heads locally, checked all worker blobs and modes and reviewed the diff. Ran all 331 tests under an isolated home with PYTHONPATH=src and python -B -m unittest discover -s tests -v (exit 0). Both new and existing image probes passed with actual local HTTP handlers and subprocess workers using an ephemeral loopback port. Verified 27 local documentation targets and the reproducible 9251-byte two-file client. The private HTTPS routing definition is prepared but not active. The next steps are disposable branch Docker checks and a hosted-only registration push, not activation. Native version, updater, standard CI and shared skill stay unchanged.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] Memory: reviewed; unchanged.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] Lessons: reviewed; no new lessons.
- [branch: feat/hosted-research-api] [rev: dae7b0c2cca4] Decisions: reviewed; no new decisions.

## Context c4b2349c6384

<!-- agent-kit:context:begin -->
Branch: main
Revision: c4b2349c638400169906665c89b636f4925198f8
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: c4b2349c6384] At c4b2349c the pilot run 52905195873 completed successfully on the exact gated tree c50a8f2a, including 92 Docker fixture tests and both non-root, no-network smoke commands. Verified both the outer digest of Actions artifact 18305191761 and its inner client archive against the local 9251-byte pair with SHA-256 58a06df9d5aba3c18dc4bc33f647cb5d80efe82462af33b33b62abfd24d05081. The six Docker test modules also passed from the versioned allowlist alone under local Python.
- [branch: main] [rev: c4b2349c6384] Promoted that exact tip by fast-forward, without tags. Verified the remote API and local origin/main ref at c4b2349c, the hosted source, and the unchanged native version, updater, standard CI and shared skill. GitHub assigned Checks 475244974 and Image 475244976. Set and verified only the Checks ID. Main push runs 52905492798 and 52905497817 skipped with publication off. Release run 52905492824 ran only its route job: all native delivery jobs skipped. No image digest or live endpoint was established by registration.
- [branch: main] [rev: c4b2349c6384] The private registry administrator path was selected. A verified private repository, environment-only publisher and distinct host read grant are required. No same-name repository or organization fallback was present at registration. The infrastructure owners prepared an inactive network route and confirmed an existing controller for the DNS prerequisite. Activation requires a real tested digest, loopback health and an operator receipt. No new sign-in, secrets in messages, public route or shared skill change.
- [branch: main] [rev: c4b2349c6384] Standard CI 52905492906 passed on c4b2349c: Python 3.11 and 3.12 each ran 331 tests. Verified zero Image artifacts from registration and native latest v0.15.2. Updated the main knowledge pointers and recorded why registration cannot stand in for a tested digest. The new record is for a future explicit service-only tip, not permission to enable publication.
- [branch: main] [rev: c4b2349c6384] Memory: reviewed; updated.
- [branch: main] [rev: c4b2349c6384] Lessons: reviewed; updated.
- [branch: main] [rev: c4b2349c6384] Decisions: reviewed; updated.
