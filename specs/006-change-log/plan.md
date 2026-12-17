# Implementation Plan: Change log and baseline diff

**Feature ID**: 006-change-log | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

`list_change_log` runs `db/queries/change_log.sql` and computes the scope delta from
`before_after` in code. The agent only summarises. Read-only.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No status reports | Reports *changes and reasons*, not task progress (that stays with Planner Agent) | ✅ |
| II | Writes | None | ✅ |
| III | Access | Project-scoped; EV-ACC-03 | ✅ |
| IV | Steps labelled | Delta and list in code; wording is AI | ✅ |
| V | Sources | Each change cites its Evidence | ✅ |
| VI | PM steps | 1 | ✅ |
| VII | Audit | This feature *reads* the audit trail | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [AI] | Recognise the question and the period; call `list_change_log(since, include_rejected)`. |
| 2 | [Code] | Run the query; pair reverts with what they revert; compute the scope delta; resolve approver names from `project_role`. |
| 3 | [AI] | Summarise: delta first, then changes grouped by requirement; a Markdown table if asked. |
