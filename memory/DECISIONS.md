# Repository decisions

Record consequential choices with date, scope, rationale, alternatives, authority
and evidence. Do not invent decisions during scaffolding. Submodule-specific
choices belong in the mapped sidecar DECISIONS.md; link shared decisions here.
Each choice includes checkout context or a precise daily-session citation, scope,
and separate integration status. Experimental choices are not trunk architecture.

## 2026-12-31 — Keep private network access separate from personal accounts

The [user's direction](STEERS.md#2026-12-31--private-hosted-release) selects the
existing private HTTPS edge, not another sign-in. A forwarded connection does
not identify a human. `--tailnet` therefore loads no caller registry. A fresh
client scope owns results and files; new scopes do not reset network quotas.
Personal accounts stay in explicitly authenticated modes or the native client.

Use the [hosted-only release path](../docs/HOSTED/operations.md#publication-and-recovery-separate-authorization)
because a native version commit would supersede the verified image source.
The code reached `main` at `c4b2349c`. Registration did not deploy an image.
[Verification](daily/2026-12-31/hosted-deploy.md#context-c4b2349c6384).

## 2026-12-30 — Keep product feedback local

The requested `/integrate-feedback` onboarding permits previews only. This checkout has no isolated delivery runner. Use one explicit [keyless dry run](../src/research_cli/feedback.py), not an automatic provider hook or Agent Kit's separate reporting flow. A live route would require separate authorization. [Checkout evidence](daily/2026-12-30/feedback-preview.md#context-4aff670906f8); not merged or published by this task.
