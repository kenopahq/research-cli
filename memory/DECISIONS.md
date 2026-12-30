# Repository decisions

Record consequential choices with date, scope, rationale, alternatives, authority
and evidence. Do not invent decisions during scaffolding. Submodule-specific
choices belong in the mapped sidecar DECISIONS.md; link shared decisions here.
Each choice includes checkout context or a precise daily-session citation, scope,
and separate integration status. Experimental choices are not trunk architecture.

## 2026-12-30 — Keep product feedback local

The requested `/integrate-feedback` onboarding permits previews only. This checkout has no isolated delivery runner. Use one explicit [keyless dry run](../src/research_cli/feedback.py), not an automatic provider hook or Agent Kit's separate reporting flow. A live route would require separate authorization. [Checkout evidence](daily/2026-12-30/feedback-preview.md#context-4aff670906f8); not merged or published by this task.
