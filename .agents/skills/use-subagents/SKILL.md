---
name: use-subagents
version: 1.5.0
description: Load at the START of any task that needs more than a handful of tool calls - implement, build, fix, debug, refactor, investigate, research, review, audit, run the tests, several files, questions or parts - and hand the work to DeepSeek Harness subagents. Says what to give away, which tool, the brief, what to do while they run, how to check and land it, what to do when one stops. Not for messages to other sessions (peer-messages), nor for a subagent on its own brief.
---

# Use subagents

Track the origin per assignment through background work, retries and resume. For a peer's task, return progress,
worker completion (K9), gaps, final answer to the requester; only the origin updates the person.
Keep requester machine, session, thread, work id with the brief. If unreachable, keep the reply pending.
Stay available; handle a separate direct request normally before delegating more work.

## 1. Decide first

Before delegating, read `docs/ORCHESTRATION.md`. Check `tooling/agent-kit/upgrade.conf` if present.
If workers are off, only `worker.<role>` agents qualify; check `workers=off`; with no such line, all do.
Prefer configured agent (e.g. `worker.scout`), then matching repository agent, then general subagent
if allowed. Brief searches as a read-only Scout.

- Delegate reading, research, tests, reviews, verifiable changes; keep tiny tasks, dependencies, decisions.
- One module, question or change per worker.
- For a question from another session, see `peer-messages`, Answer.
- One per lookup, 2-4 per survey, max 5 concurrent; one reviewer per 3-4 builders.
- For 3+ workers, save plans and briefs first (`python3 tooling/agent-kit/daily.py note --stream <yours> --note "..."`); reread after compaction.

## 2. Pick the tool

- `subagent_user`: repository agents (`.dsh/agents/`, `list_useragents`).
- `subagent`: general tasks; sees only the brief.
- `subagent_fork`: short steps needing conversation history; carries every completed turn on every call.
- `workflow`: only when the person asks for a workflow.

## 3. Start

- Start independent workers together, in one message, in background, with unique short names: lowercase, digits, hyphens.
- The tree shares capacity (default 8), depth limits. `list_agents` includes past workers; call it only for a name you lost.
- Every writer gets its own worktree and disjoint paths. Require its own clean index from a commit; never copy staged changes
  or inherit the parent's `GIT_INDEX_FILE`.
- A worktree separates only the repository's files. Specify substitutes for the home folder, caches, sign-ins, databases, ports.

## 4. The brief

Write briefs and follow-ups as `paratactic` says (K14). A subagent has no `skill` tool in some roles; name the file.
Require one verdict on the first line. Scout: FOUND, NOT FOUND or PARTIAL. Reviewer: SHIP or NO-SHIP.
Builder: READY or NOT READY. A required test failing, skipped or unverified means NOT READY.
Keep only the assigned role. Include job instructions:

```text
Goal: `export --csv` quotes comma-bearing fields.
Owns: Only src/export/, tests/export/ under /work/shop-csv.
Start: In /work/shop run `python3 tooling/agent-kit/worktree.py start csv --from HEAD`; absolute paths.
Shared: HOME=/tmp/csv-home, port 8099; verify imports from /work/shop-csv/src.
Decided: Standard library only; keep column order.
Done when: Regression fails then passes; `make test-export` passes; commit via gates.
  Before returning, collect each required shell job in this run with `job_output`.
  If blocked, use `wait: true` with a bounded `timeout_ms`. Never poll.
  Don't rely on the parent or a later run to recover it.
Return: Read .agents/skills/paratactic/SKILL.md first. Put the verdict alone on the first line.
  Builder: READY or NOT READY. A required test failing, skipped or unverified means NOT READY.
  Reviewer: SHIP or NO-SHIP. Scout: FOUND, NOT FOUND or PARTIAL.
  Report final status, exit code and test outcome, not a launch notice. Mark missing results unverified.
  Include commit, evidence, gaps; under 500 words; link logs.
Rules: Follow AGENTS.md. Never push, merge, change versions. Return questions to me.
```

Ask for findings and paths, not file contents.
Brief builders: check `git status` before starting; stage only your paths; stop before gating on foreign changes,
including inherited daily records; gates may restage repairs.
Compare `git write-tree` and `git diff --cached` before and after `tooling/agent-kit/check.sh --index`.
On unexpected changes, stop without committing or resetting. Report delta. Lead gates the final result in owning checkout.

## 5. While they run

- Work outside their paths. Lead: if waiting only for child agents, end your turn. Their notices start another. Never sleep or poll.
- If child notices would be lost, use `wait_agent` with one long `timeout_ms`, never for shell jobs.
- `send_message` reaches a running worker's next step.

## 6. When one finishes

1. Track each worker's name, role, first-line verdict and next step. Route K9 lines through origin.
   Group all worker lines already ready for the same requester, assignment, revision
   and reply links, keeping each worker's name, exact first line and next step. Do not delay a required K9 report for a
   timer. If a combined report would exceed the first-line or total limit, split it losslessly into ordered `NOTICE:`
   lines: linked with an inbound ID; else the same unique peer without `inReplyTo`, with the work reference. Never
   merge different requesters, assignments or revisions.
2. Inspect commit and diff; run the named test.
3. Every risky change gets a reviewer before it lands, in fresh context. On NO-SHIP the builder fixes the findings.
   Same reviewer rechecks. After two rounds decide yourself or replan.
4. When authorized, land serially, dependencies first: `worktree.py finish <name> --push`. Test it.
5. Continue with `send_message`. New subject, new worker.
6. Workers cannot use `ask_user_question`. Resolve facts first. Return gaps to the requester; only the origin asks (K12).
   Pass answers back with `send_message`.

## When it goes wrong

- **Refused, capacity reached:** nothing is queued. Wait for capacity or reuse a worker.
- **Refused, too deep:** do that part yourself.
- **Configured role failed before work:** Acceptance is not a start. If a role fails without a report
  (for example `UNSUPPORTED_OPTION`), confirm it stopped and check
  the worktree and commits. Check outputs too. Silence proves nothing. If unsure, do not reassign.
  Do not loop or guess the option. If nothing started, report the Host error
  and use next eligible worker with same brief and limits. With `workers=off`, never substitute a general worker.
  If none qualifies, do allowed work yourself and say why; report any required role still missing.
- **Stopped part way:** check `git status` and commits, then `send_message` gaps. Don't restart.
- **Two writers on one path:** stop one with `send_message`. Keep one version. Give the other writer a new path.
- **Drifted or came back thin:** fill gaps in the brief.
- **No subagent tools:** work step by step yourself and say so.
