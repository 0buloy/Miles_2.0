# Implementation Plan: Milestone readiness

**Feature ID**: 003-milestone-readiness | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

One tool (`check_readiness`) does the work: SQL for structure, Graph for live task state,
`readiness.py` for the rules. The model only resolves the question to a milestone and
explains the result. "Draft fixes" reuses `propose_changes`.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No status stored or reported as a status report | Planner state is read live for a single milestone question; no report is produced | ✅ |
| II | Only `approvals.apply()` writes | Read-only; fixes go through a `ReadinessFix` proposal | ✅ |
| III | Access cases | EV-RDY-05 (member), EV-ACC-03 (other project) | ✅ |
| IV | Steps labelled; status in code | RAG computed in `readiness.py` (CHK-15) | ✅ |
| V | Sources and gaps | Reasons carry codes; missing dates and Planner errors go to gaps | ✅ |
| VI | 3 or fewer PM steps | US1: 1, US2: 3, US3: 0 | ✅ |
| VII | One project | `check_readiness` is project-scoped | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [AI] | Recognise a readiness question; call `check_readiness(milestone="UAT")`. |
| 2 | [Code] | Resolve the milestone by code or name; if ambiguous, return `options` and send the picker card. |
| 3 | [Code] | Run `milestone_readiness.sql`; read the tasks' Planner state live; apply the rules; build reasons and gaps. |
| 4 | [AI] | Explain: status first, then at most 5 reasons, then recommended next steps. |
| 5 | [Code] | Render the answer; PM/deputy with Red or Amber gets a "Draft fixes" action. |
| 6 | [Person] | (Optional) PM taps "Draft fixes". |
| 7 | [AI] | Draft tasks for prerequisites with none, and links for related unlinked tasks; `propose_changes(kind=ReadinessFix)`. |
| 8 | [Person] → [Code] | Approve → `approvals.apply()`. |

Heads-up (US3): the daily `/api/jobs/digest` run also checks opted-in PMs' milestones that
are 5 working days away, and sends at most one card per milestone. The sent marker is
stored in `conversation_ref` metadata.

## Rule settings (App Service settings, with defaults)

| Setting | Default |
|---|---|
| `READINESS_RED_RISK_SCORE` | 15 |
| `READINESS_AMBER_RISK_SCORE` | 8 |
| `READINESS_SOON_WORKING_DAYS` | 10 |
| `READINESS_HEADSUP_WORKING_DAYS` | 5 |
