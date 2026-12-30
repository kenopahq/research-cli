# Repository notes

Current, non-obvious facts about the owned repository. Cite source paths and the
revision or test evidence checked. Update when those facts change; unverified
assumptions stay explicitly labelled. No implementation review has been performed
by the installer.

## Purpose and boundaries

The [feedback command](../src/research_cli/cli.py) runs before provider configuration and updates, even on invalid input. [Isolation tests](../tests/test_feedback.py) cover that boundary and distinguish a search for “feedback” from the command. [Checkout evidence](daily/2026-12-30/feedback-preview.md#context-4aff670906f8).

## Integration points

Link canonical source contracts and mapped submodule notes; do not copy them.

## Constraints and gotchas

Record only evidence-backed facts; reusable findings belong in LESSONS.
