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

## Context 932b08a9a3d0

<!-- agent-kit:context:begin -->
Branch: main
Revision: 932b08a9a3d069cdb463c6be13845d9b0c421422
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 932b08a9a3d0] User direction recorded in R2: push main and use the existing KCD, container-stacks and Ansible journey for automatic deployment. Asking the user to identify a separate registry issuer before reconciling the normal operator path was the wrong dependency. The operator owns the managed route. Scout main-release inspects how to prevent the native version commit from displacing the checked main commit. The previous registration evidence commit 932b08a9 remains local. Keep private access, existing native fallback and tested source provenance.
- [branch: main] [rev: 932b08a9a3d0] The operator confirmed the normal route: every main push runs Checks, the successful linked Image workflow supplies a v1 record for that SHA, and KCD verifies current main, updates container-stacks and calls Ansible. No source-side deployment command. The registered workflow IDs are unchanged. The owner reports 27 offline adapter checks passed; I inspected the pinned registration, H1 health assertion and pull failure guard. This is not a live receipt.
- [branch: main] [rev: 932b08a9a3d0] Both the independent scout and the lead found that an automated native version commit would supersede the tested main SHA. Builder main-publish owns the three workflow changes and regression tests in a clean linked checkout. Use the existing managed publisher names only inside the credentialed job. Constrain the exact destination and source identity first. The operator and I verified the two names, not values or actual grants. Keep the publisher off pending private access verification. The native release remains available by main-only manual dispatch. The new operator guide and release docs replace subject-based routing. A separate reviewer must verify privilege boundaries, release behavior and the ordinary main trigger.
- [branch: main] [rev: 932b08a9a3d0] The managed assignment index and operator provisioning confirm that the existing standard names are intended for this project and the normal H1 worker. They do not prove private registry visibility or target-specific access. The owner is preparing the standard guarded stack path against offline fixtures. Investigate a read-only metadata check at the existing use sites, without supplying any grant to the agent. Do not try a push, an unverified pull or automatic repository creation to discover access.
- [branch: main] [rev: 932b08a9a3d0] The operator confirmed the normal assignments may check repository metadata only. Builder hub-check will add a manual, main-only metadata check and offline tests. No checkout or caller code may run with assigned publisher credentials, no image or admin operation, and no response details in output. Only explicit private, readable and writable flags can succeed. An absent field or failed check proves nothing. The regular Checks and Image route stays independent of this diagnostic. The H1 operator owns its own native read check. The local shared CLI executable is absent, so no external documentation or provider queries were made.
- [branch: main] [rev: 932b08a9a3d0] At local 932b08a9 verified the original two-file archive over isolated TLS using the target DNS name with test-only name resolution and a temporary certificate. Capabilities and offline Telegram catalogs succeeded. The same certificate failed when addressed as an IP. No external DNS, real edge, provider or private data was involved. The operator tested the worker lookup of the skipped registration SHA. A missing manifest cannot prove or disprove pull access.
- [branch: main] [rev: 932b08a9a3d0] Main workflow builder returned 8cf37b9a. Reviewed the exact five-file patch, tree bcbf1799 and unchanged staged diff checksum 9d02a71c. Fresh local discovery of test_hosted_publish.py passed all 25 cases with exit 0. No automatic native release remains. Reviewer main-review is checking the exact committed routing and publisher contract separately before integration.
- [branch: main] [rev: 932b08a9a3d0] Reviewer main-review rejected the first workflow candidate. With validation assumed complete, a simulated publish-only retry at the correct main SHA reached the stub registry despite disabled enrollment or a missing target. The evidence step was too late. Returned to main-publish for a pre-login recheck and failing regressions. Cancel queued and running Image jobs when disabling publication; GitHub variable snapshots on retry have not been verified.
- [branch: main] [rev: 932b08a9a3d0] Inspected the separate isolated registry candidate and its synthetic tests. The builder added a ninth case for otherwise valid but incomplete responses. A fresh read-only reviewer must verify the committed step and its failure behavior independently before it reaches main. Only the lead may run it at the managed use site.
- [branch: main] [rev: 932b08a9a3d0] At 74cd4c83 I verified the exact reviewed parent, diff d0ff3c3c, tree 89893748 and all three paths. My clean-home registry test run passed all 9 cases (exit 0). Independent reviewer hub-review returned SHIP after its own 9 cases and diff check. The fixed auth and metadata requests are not evidence of live registry rights. Recheck that the job environment still permits only main and that no same-name overrides exist before dispatch.
- [branch: main] [rev: 932b08a9a3d0] At 7f9c9459 reviewed all three changed paths, parent 8cf37b9a, tree d2d01437 and diff bd8ef6a7. All 26 focused tests passed independently (exit 0). The shipped pre-login guard now rejected disabled, missing-target, wrong-target, wrong-repository, changed-workflow and stale-commit fixtures and accepted the matching run. The credentialed step is unchanged. The earlier reviewer is verifying the fix independently.
- [branch: main] [rev: 932b08a9a3d0] Inspected the operator’s revised manifest template: approved digest, pull_policy never after the managed pull, loopback-only, --tailnet, non-root, read-only, tmpfs, no provider accounts. The operator is testing actual binding checks, retry and first-pin behavior. No live deployment receipt. Remote main still c4b2349c, native latest v0.15.2, both registered workflows active, only the matching Checks ID is configured for publication.
- [branch: main] [rev: 932b08a9a3d0] Reviewer main-review returned SHIP at 7f9c9459 after rerunning the 26 cases and a separate retry probe against a registry stub. Only the valid retry reached the stub. Merged that head and the independently approved 74cd4c83 locally without committing, then verified every worker blob and mode, reviewed the combined diff and checked all 82 local links and anchors. Four workflow files passed duplicate-key and trigger checks, 19 Bash steps passed syntax checks, and the isolated Python step compiled.
- [branch: main] [rev: 932b08a9a3d0] The integrated clean-home suite (PYTHONPATH=src, Python -B -m unittest discover -s tests -v) passed all 344 tests, exit 0. The archive is byte-identical to the previously checked 9251-byte pair with the same two source bytes and modes. Verified no changes from origin/main to the native version, updater, shared skill, service code, packaging scripts, pilot or general CI. This main push will start Checks and register the read-only workflow; Image must stay off until private authorization is verified.
- [branch: main] [rev: 932b08a9a3d0] Memory: reviewed; updated.
- [branch: main] [rev: 932b08a9a3d0] Lessons: reviewed; updated.
- [branch: main] [rev: 932b08a9a3d0] Decisions: reviewed; updated.

## Context 2c584d7cf2ae

<!-- agent-kit:context:begin -->
Branch: main
Revision: 2c584d7cf2ae01417333767d13a6c556bbaaeadd
Scope: checkout
Verification: GitHub ref, workflow bytes, CI logs and two-file client artifact
Integration: merged
Target: refs/remotes/origin/main
Integration-evidence: 2c584d7cf2ae01417333767d13a6c556bbaaeadd
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 2c584d7cf2ae] Ordinary main push 2c584d7c reached the remote with gated tree 5f4803d3 (staged diff 832f2b73). The working tree, knowledge and index gates passed, and the post-commit tree and all three parent IDs matched. Verified the remote main ref and exact workflow contents. [CI](https://github.com/kenopahq/research-cli/actions/runs/52910401115) passed 344 tests each on Python 3.11 and 3.12. [Checks](https://github.com/kenopahq/research-cli/actions/runs/52910401201) passed 92 tests. Archive 18308065368 matched the Actions ZIP digest and the source pair, inner SHA-256 58a06df9d5aba3c18dc4bc33f647cb5d80efe82462af33b33b62abfd24d05081. No Release binaries run, no native tag change.
- [branch: main] [rev: 2c584d7cf2ae] Verified the main-only environment policy, exact diagnostic bytes, intended repository assignments and no same-name environment or organization override. The [metadata-only run](https://github.com/kenopahq/research-cli/actions/runs/52910475323) failed closed: private, readable and writable were all unknown. Nothing established absence, denial, private visibility or authority. [Image](https://github.com/kenopahq/research-cli/actions/runs/52910487235) skipped both jobs and produced no evidence. Asked the operator to check managed bootstrap inventory. Do not publish, pin or activate ingress on the basis of these results.
- [branch: main] [rev: 2c584d7cf2ae] Updated the operations index and the decision status with the verified source-side result. No service activation, credential or native changes in this evidence update.
- [branch: main] [rev: 2c584d7cf2ae] Memory: reviewed; unchanged.
- [branch: main] [rev: 2c584d7cf2ae] Lessons: reviewed; no new lessons.
- [branch: main] [rev: 2c584d7cf2ae] Decisions: reviewed; updated.

## Context d72dd22fecfa

<!-- agent-kit:context:begin -->
Branch: main
Revision: d72dd22fecfa0d9f4ed9517bf28fb847e8ea5a66
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: d72dd22fecfa] Recorded the user correction: ask operator-infra-delivery for registry privacy and KCD/H1 access; do not ask the user. Requested operator verification for dublok/research-cli on main d72dd22.
- [branch: main] [rev: d72dd22fecfa] Memory: reviewed; unchanged.
- [branch: main] [rev: d72dd22fecfa] Lessons: reviewed; no new lessons.
- [branch: main] [rev: d72dd22fecfa] Decisions: reviewed; no new decisions.

## Context a1a2d6b54eea

<!-- agent-kit:context:begin -->
Branch: main
Revision: a1a2d6b54eeada256c02098e9257577615ddc2fa
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: a1a2d6b54eea] Operator-infra-delivery rechecked the user-directed registry request: it cannot confirm private visibility or managed publisher/H1 access, and no authorized registry owner is reachable through the available operator path. Publication and activation remain off; the bootstrap condition is unchanged.
- [branch: main] [rev: a1a2d6b54eea] Memory: reviewed; unchanged.
- [branch: main] [rev: a1a2d6b54eea] Lessons: reviewed; no new lessons.
- [branch: main] [rev: a1a2d6b54eea] Decisions: reviewed; no new decisions.

## Context c22af803e0bf

<!-- agent-kit:context:begin -->
Branch: main
Revision: c22af803e0bfe765a2cbf963b989188daac9e080
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: c22af803e0bf] Operator confirmed docker.io/dublok/research-cli is private and publisher/H1 access is verified. Enabled RESEARCH_API_IMAGE and RESEARCH_HOSTED_ENABLED and pushed a fresh checked main commit to start Image publication.
- [branch: main] [rev: c22af803e0bf] Memory: reviewed; unchanged.
- [branch: main] [rev: c22af803e0bf] Lessons: reviewed; no new lessons.
- [branch: main] [rev: c22af803e0bf] Decisions: reviewed; no new decisions.

## Context 808449004209

<!-- agent-kit:context:begin -->
Branch: main
Revision: 80844900420946f2f1d215b30511a7409dc0def5
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 808449004209] Updated the hosted Research skill to be API-only, point to https://research.h1.niyz.com with Tailscale auth, and remove native CLI and feedback instructions.
- [branch: main] [rev: 808449004209] Memory: reviewed; unchanged.
- [branch: main] [rev: 808449004209] Lessons: reviewed; no new lessons.
- [branch: main] [rev: 808449004209] Decisions: reviewed; no new decisions.

## Context b3ba5ac3f201

<!-- agent-kit:context:begin -->
Branch: main
Revision: b3ba5ac3f2010680b77a4aea3e61cf2c5575b423
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: b3ba5ac3f201] Recorded the user instruction to uninstall the native Research CLI and use the hosted API only. Removed the editable native package from the test venv; no native executable is on PATH. Asked the shared-skill owner to replace the native shared skill now.
- [branch: main] [rev: b3ba5ac3f201] Memory: reviewed; unchanged.
- [branch: main] [rev: b3ba5ac3f201] Lessons: reviewed; no new lessons.
- [branch: main] [rev: b3ba5ac3f201] Decisions: reviewed; no new decisions.

## Context 53dce1c2df23

<!-- agent-kit:context:begin -->
Branch: main
Revision: 53dce1c2df23cb7cbb8af12448f1a52f5aab41a8
Scope: checkout
Verification: not-recorded
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

- [branch: main] [rev: 53dce1c2df23] Made the hosted client default to https://research.h1.niyz.com with Tailscale auth when no token is configured. Preserved explicit bearer and custom-origin modes; updated the API-only skill and tests.
- [branch: main] [rev: 53dce1c2df23] Memory: reviewed; unchanged.
- [branch: main] [rev: 53dce1c2df23] Lessons: reviewed; no new lessons.
- [branch: main] [rev: 53dce1c2df23] Decisions: reviewed; no new decisions.
