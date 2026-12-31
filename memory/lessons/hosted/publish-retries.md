# Recheck before registry login

- **Domain:** hosted
- **Date:** 2026-12-31
- **Pattern-Key:** hosted.publish-retries
- **Confidence:** high
- **Evidence:** [Publish-only simulation](../../daily/2026-12-31/hosted-deploy.md#context-932b08a9a3d0)
- **Status:** active

<!-- agent-kit:context:begin -->
Branch: main
Revision: 932b08a9a3d069cdb463c6be13845d9b0c421422
Scope: checkout
Verification: local review of candidate 8cf37b9a with a stub registry
Integration: unknown
Target: unknown
Integration-evidence: none
Deployment: unknown
Owner: repository
<!-- agent-kit:context:end -->

## Situation

A publish job can be retried without repeating its prerequisite job.

## Decision

Recheck the source ID, destination, enrollment and triggering Checks event
in [Image](../../../.github/workflows/image.yml) immediately before login.

## Reasoning

A current commit says nothing about authorization. A check at evidence upload
can stop delivery, but cannot undo a registry push.

## Outcome

In the original candidate, the isolated job reached a stub registry even with
publication disabled or the destination unset. A stale commit was rejected.
The [regression test](../../../tests/test_hosted_publish.py) at `7f9c9459`
rejected all six invalid cases and accepted the matching run. This simulation
did not establish when GitHub refreshes variables.

## Lesson

Test the publish step without its prerequisite. When disabling publication,
[cancel outstanding jobs](../../../docs/HOSTED/operations.md#recovery) too.
