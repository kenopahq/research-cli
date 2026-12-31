# Workflow registration is not image publication

- **Domain:** hosted
- **Date:** 2026-12-31
- **Pattern-Key:** hosted.registration-is-not-publication
- **Confidence:** high
- **Evidence:** [Main registration](../../daily/2026-12-31/hosted-deploy.md#context-c4b2349c6384)
- **Status:** active

<!-- agent-kit:context:begin -->
Branch: main
Revision: c4b2349c638400169906665c89b636f4925198f8
Scope: checkout
Verification: GitHub workflow, job and artifact metadata at this revision
Integration: merged
Target: refs/remotes/origin/main
Integration-evidence: c4b2349c638400169906665c89b636f4925198f8
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

## Situation

The Docker pilot succeeded. GitHub assigned both workflow IDs on the first
hosted-only main push, but publication was off.

## Decision

Require the actual successful Checks job attempt and the matching Image evidence.
Neither a branch archive nor a workflow ID identifies a tested registry digest.

## Reasoning

The [publisher](../../../.github/workflows/image.yml) checks the source, commit
and specific job attempt before publishing. Rerunning Image alone cannot replace
a skipped Checks job.

## Outcome

The [Checks run](https://github.com/kenopahq/research-cli/actions/runs/52905492798)
and [Image run](https://github.com/kenopahq/research-cli/actions/runs/52905497817)
both existed and both skipped. The latter had zero artifacts.

## Lesson

Verify the linked job attempts, tested digest and deployment receipt. Do not
treat workflow registration or a client archive as proof of deployment. Use
the [current main push procedure](../../../docs/HOSTED/operations.md#automatic-delivery-and-recovery),
not the registration commit's subject, to select the release.
