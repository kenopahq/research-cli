# Repository runbook

Verified procedures for operating, developing, diagnosing, and recovering this
repository. Root AGENTS.md keeps the command index; link it rather than copying it.
Record prerequisites, working directory, expected result, verification date, and
evidence. Commands not executed and observed stay `UNVERIFIED`.

## Procedures

| Task | Procedure or canonical pointer | Status | Evidence |
|------|--------------------------------|--------|----------|
| Check a normal main push | In GitHub Actions for [the pushed commit](../docs/HOSTED/operations.md#automatic-delivery-and-recovery), verify CI, the Checks job and the two-file artifact. With publication off, expect Image to skip and no native release. | Verified 2026-12-31 with publication off; no deployment | [Main push evidence](daily/2026-12-31/hosted-deploy.md#context-2c584d7cf2ae) |
| Check the hosted pair and container | From the reviewed repository root on Linux with Docker and Python 3.11+, [run the pilot](../docs/HOSTED/operations.md#reproduce-the-branch-pilot). Expect both offline smoke modes and a reproducible two-file archive. | Verified in CI 2026-12-31, not a live deployment | [Main evidence](daily/2026-12-31/hosted-deploy.md#context-c4b2349c6384) |
| Check local feedback previews | On Linux with Node 24 and npm, [install the pinned archive](../docs/FEEDBACK.md#operator-setup-for-preview-only) outside Git in a clean runner home. Run [both examples](../skills/research-cli/SKILL.md#feedback-preview) with this checkout's editable CLI. Expect exit 0, `preview`, channel `research-cli`, no outbox. | Verified locally 2026-12-30, not delivery | [Checkout evidence](daily/2026-12-30/feedback-preview.md#context-4aff670906f8) |

## Recovery

No recovery procedure verified yet. Record the failure condition, recovery steps,
and the check proving recovery when one is actually exercised.
