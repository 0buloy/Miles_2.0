# Implementation Plan: Planner change alerts

**Feature ID**: 008-planner-alerts | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

The existing `planner-sync` job (every 15 minutes) gains a second half: for linked tasks
it compares what Planner returns now with `task_watch`, records `planner_change` rows,
re-runs the readiness rules before and after for the affected milestones, and sends one
`change_alert` card per project when something needs the PM. No model is involved in
detecting or ranking changes; the model only sees them later, as tool results, when
someone asks a question.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | Planner state not stored as truth | `task_watch` and `planner_change` are the 1.2.0 exception: linked tasks only, no assignee names, 90-day history, never read as the current state (answers read Planner live) | ✅ |
| II | Only `approvals.apply()` writes | Alerts write nothing; fixes are `ReadinessFix` / `LinkSuggestion` proposals | ✅ |
| III | Untrusted content | Task titles shown on cards are data; the alert job runs as a System caller limited to one project | ✅ |
| IV | Code, not AI | Detection, readiness before/after, attention level, batching: all code (`change_watch.py`, `readiness.py`) | ✅ |
| V | Evidence | Every alert line names the task and milestone codes; answers cite "Planner:" changes with dates | ✅ |
| VI | PM time | Opt-in; one card per project per sync; working hours only; only attention items trigger a card; mute/stop in one tap | ✅ |
| VII | One project, audit | One card per project; `planner_change` is the audit of what Miles saw | ✅ |
| VIII | Traced | See `tasks.md`; CHK-21 unit tests | ✅ |

## Flow (inside `planner-sync`, per project)

| # | Label | Step |
|---|---|---|
| 1 | [Code] | List the plan's tasks (one Graph call; includes `@odata.etag`). Existing sync: upsert `task` rows, titles, new unlinked tasks. |
| 2 | [Code] | For each linked task: missing from the list → `GET /planner/tasks/{id}`; 404 → Deleted, other plan → PlanMoved (FR-ALR-006). |
| 3 | [Code] | `change_watch.detect(before=task_watch, after=now)` → events. Unchanged etag → skip. |
| 4 | [Code] | For each milestone reached from a changed task (`db/queries/milestone_readiness.sql`): `readiness.evaluate` with `as_before(...)` tasks and with live tasks → `milestone_alert`. Plus `task_alerts` for deletes, moves, unassigned, alert buckets. |
| 5 | [Code] | Insert `planner_change` rows (event key, level, milestones); update `task_watch`. |
| 6 | [Code] | For each opted-in PM/deputy not muted and inside the send window: `build_batch` over the project's un-alerted changes; if `send`, render `change_alert` and send it proactively; set `alerted_at`. |
| 7 | [Person] | Optional: "Check readiness" (→ `003` answer, with "Draft fixes") or "Propose removing its links" (→ `LinkSuggestion`), then Approve. |

When someone asks a question (US3), `check_readiness` and `list_change_log` read
`db/queries/planner_changes.sql`; the instructions tell the model to cite those lines as
"Planner: …" history and to keep the live items as the current state.

## Data

| Table | What | Retention |
|---|---|---|
| `task_watch` | One row per linked task: etag, plan, bucket name, due date, percent, assignee count | Deleted when the task has no links |
| `planner_change` | One row per detected event, with level, milestones affected and `alerted_at` | 90 days (`ALERTS_HISTORY_DAYS`), deleted by the `expire` job |
| `conversation_ref` | `alerts_opt_in`, `alerts_muted_until` | With the conversation |

## Settings

| Setting | Default |
|---|---|
| `ALERTS_START_HOUR` / `ALERTS_END_HOUR` | 8 / 18 (PM's time zone, Monday–Friday) |
| `ALERTS_BUCKETS` | `Blocked` |
| `ALERTS_RECENT_DAYS` | 7 |
| `ALERTS_MAX_ITEMS` | 10 |
| `ALERTS_MUTE_DAYS` | 7 |
| `ALERTS_HISTORY_DAYS` | 90 |

## Graph notes (R-16)

Polling every 15 minutes is the design. As far as we know, Microsoft Graph offers no change
notifications for Planner tasks and its Planner delta query is beta and delegated-only;
R-16 checks this on day 1. If an app-only push or delta becomes available, it replaces
step 1 without changing steps 2–7.
