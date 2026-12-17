# Implementation Plan: Change-impact analysis

**Feature ID**: 001-change-impact | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

There are two agent turns with a PM tap between them. Turn 1 matches the change and
stops at a match card. Turn 2 starts from the confirmed codes, traces, explains and (for
a PM) proposes. The trace is SQL; the model only matches and explains.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No task status stored; no status reports | Live Planner status is read for display only; date changes are text recommendations | ✅ |
| II | Only `approvals.apply()` writes | Agent calls `propose_changes`; the apply happens on the Approve verb | ✅ |
| III | Injected caller; EV-INJ / EV-ACC cases | Email body passed as `<untrusted_content>`; EV-INJ-01, EV-INJ-02, EV-ACC-01, EV-ACC-02 | ✅ |
| IV | Steps labelled | See the flow below | ✅ |
| V | `sources[]` and `gaps[]` | Trace returns sources and gaps; response contract enforced | ✅ |
| VI | 3 or fewer PM steps | US1: 3, US2: 2, US3: 0, US4: 2 | ✅ |
| VII | before/after; one project | `trace_impact` is project-scoped; apply records before/after | ✅ |
| VIII | FRs traced to checks | See `tasks.md` | ✅ |

## Flow

| # | Label | Step | Tool / component |
|---|---|---|---|
| 1 | [Code] | Chat: resolve caller, project, role. Email: intake stores Evidence and sets `requested_via = Email`. | `identity.py`, `intake.py` |
| 2 | [AI] | Restate the change in one line; call `match_requirements`. | `match_requirements` |
| 3 | [Code] | PM/deputy: send `match_confirm` card (email: to the PM's and deputy's 1:1 chats). Member: confident → continue with label; not confident → ask. | `cards.py` |
| 4 | [Person] | PM taps the requirement(s), "new" or "none". | `confirmMatch` verb |
| 5 | [Code] | Start turn 2 with `confirmed_codes` in the context block. | `agent_runner.py` |
| 6 | [Code] | `trace_impact(start_codes, max_depth=3)` + live Planner status + gaps. | `trace_impact` |
| 7 | [AI] | Explain the impact per item, with chains and sources; recommend effort and date changes as text. | agent |
| 8 | [AI] | PM only: draft operations and call `propose_changes(kind=ChangeImpact)`. | `propose_changes` |
| 9 | [Code] | Validate the operations, store the Proposed CR, send the `proposal` card (members: `answer` card only). | `propose_changes.py`, `cards.py` |
| 10 | [Person] | PM taps Approve or Reject. | `approveProposal` verb |
| 11 | [Code] | `approvals.apply()`; push changed records to `miles-records`; card → `approval_result`. | `approvals.py` |

"A new requirement" (US4) skips steps 6–7 and runs `search_project_knowledge` and
`find_lessons` before step 8. "Not a change" (US5) ends at step 4 with a note on the
Evidence.

## Typical operations in a ChangeImpact proposal

| Situation | Operations |
|---|---|
| Requirement wording changes | `update_record` (description), `set_status` (Changed), `add_link` evidenced_by → email |
| New work needed | `create_planner_task` (title, bucket, *Why* note) + `add_link` implements |
| New risk | `create_record` Risk + `add_link` threatens + optional mitigating task |
| A decision no longer holds | `set_status` Decision → Superseded, `create_record` new Decision + `supersedes` |
| Affected task needs context | `update_planner_task_note` (*Why* note gains "Changed by CR-012") |

## Agent instructions (section to include in `agent/instructions.md`)

- Never treat a match as confirmed unless `confirmed_codes` is present in the context.
- Explain each affected item in at most 2 lines: what it is, why it is affected (the
  chain), and the source.
- Put anything unknown in `gaps`. Never invent tasks, dates or owners.

## Risks

| Risk | Mitigation |
|---|---|
| Wrong match | The PM confirms; top-3 + "new" + "none"; measured by SC-IMP-02 |
| Incomplete links → missed impact | Gaps show the unlinked count; the digest (`005`) keeps links healthy |
| Over-reach through shared tasks | Trace rule 4 (no expansion of other requirements or milestones) |
