# Repository notes

Current, non-obvious facts about the owned repository. Cite source paths and the
revision or test evidence checked. Update when those facts change; unverified
assumptions stay explicitly labelled. No implementation review has been performed
by the installer.

## Purpose and boundaries

The [feedback command](../src/research_cli/cli.py) runs before provider configuration and updates, even on invalid input. [Isolation tests](../tests/test_feedback.py) cover that boundary and distinguish a search for “feedback” from the command. [Checkout evidence](daily/2026-12-30/feedback-preview.md#context-4aff670906f8).

## Integration points

The [private network mode](../docs/HOSTED/operations.md#private-tailscale-network)
does not identify users or load accounts. An older client can read capabilities
but lacks the [invocation scope](../docs/HOSTED/api.md#requests) for jobs. Use
the matching client pair. [Main verification](daily/2026-12-31/hosted-deploy.md#context-c4b2349c6384).

## Constraints and gotchas

Record only evidence-backed facts; reusable findings belong in LESSONS.
