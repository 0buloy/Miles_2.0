# Implementation Plan: Weekly link check

**Feature ID**: 005-unlinked-digest | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

A scheduled job runs code for the lists (SQL) and calls the agent once per project, only
to suggest links for the unlinked tasks. The card's button turns the ticked suggestions
into an ordinary `LinkSuggestion` proposal.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No status reports | Lists link health, not task progress | ✅ |
| II | Only `approvals.apply()` writes | LinkSuggestion proposal | ✅ |
| III | Injected caller | The job runs as the system with the PM as the intended approver; tools are called with a system caller limited to that project | ✅ |
| IV | Steps labelled | Lists and percentages in SQL/code; only suggestions are AI | ✅ |
| V | Gaps | Tasks with no suggestion are shown as such | ✅ |
| VI | PM time | Weekly, opt-in, never empty, no reminders | ✅ |
| VII | One project per card | One card per project | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [Code] | Logic App → `/api/jobs/digest` (hourly). Select opted-in PMs whose local time is Monday 08:00–08:59 and who haven't had this week's digest. |
| 2 | [Code] | `planner-sync` for the project, then `link_health.sql`. Nothing to report → stop. |
| 3 | [AI] | One agent turn with the unlinked tasks: suggest at most one link each, with confidence (`match_requirements`, `get_records`). Output: a JSON list, validated in code. |
| 4 | [Code] | Render the `digest` card; store the suggestions under a `digest_id`. |
| 5 | [Person] | Tick or untick, then tap "Propose selected links". |
| 6 | [Code] | Build the `LinkSuggestion` proposal **in code** from the stored suggestions (no second model call) and send the proposal card. |
| 7 | [Person] → [Code] | Approve → apply. |

The system caller used in step 3 has `roles = {"System"}`, is limited to the one project,
and is allowed only read tools. `propose_changes` is not available in a digest turn.
