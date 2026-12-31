# Repository steers

Explicit user direction for this repository: corrections and confirmations, newest
first. Record the user's own words with date and scope; do not turn a paraphrase
into authority. Redact secrets. Mark superseded directions and link replacements.
Standing wishes also become repository rules, at once (K11).

<!--
- Rule: <imperative>
  Why: user, <YYYY-MM-DD>: "<verbatim quote>"
  Applies: <scope and trigger>
  Evidence: <conversation or user-approved record>
-->

## 2026-12-31 — Automatic delivery from main

> i dont get this? just use KCD. talk to operator-infra-delivery it will help you. my wish is simple. it should be disrtributed by container-stacks when i push to main (i and you gonna always push main) it will be auto deployed with ansible journey.

See R2. This replaces the special commit subject and the separate manual handoff
for each deployment. The operator owns the KCD registration, stack pin and
Ansible route. [Context](daily/2026-12-31/hosted-deploy.md#context-932b08a9a3d0).

## 2026-12-31 — Private hosted release

- Access: “just use tailscale network, like we have for teams cli. dont make things overengineered”. Reuse the private network without a second sign-in. See R1.
- Promotion: “Go with MAIN”. This supersedes the earlier branch-only pilot for the reviewed hosted changes and a private image with the operator's grant. It does not authorize a native release or replacing the shared skill.
- [Decision context](daily/2026-12-31/hosted-deploy.md#context-dae7b0c2cca4). Approval is not evidence of deployment.
