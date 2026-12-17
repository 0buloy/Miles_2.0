# Implementation Plan: Close-out lesson drafting

**Feature ID**: 007-closeout-lessons | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

**Scope**: specified now, built after the hackathon. Only the redaction module
(`redaction.py`) and its tests are scaffolded now, because the prepared lessons set
also needs them.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No status reports | Lessons, not progress | ✅ |
| II | PM approves | One `LessonDraft` approval by the PM or deputy shares the ticked lessons; a CHECK constraint stops Approved without redaction and approver | ✅ |
| III | Untrusted content | Lesson text is untrusted when reused (EV-INJ-06) | ✅ |
| IV | Redaction in code | `redaction.py` (CHK-16); the model's draft is redacted again after approval | ✅ |
| V | Sources | Each lesson lists its source codes | ✅ |
| VI | Steps | PM: 2 | ✅ |
| VII | Minimise | Customer details are removed before any cross-project view | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [Code] | Role check; collect inputs with SQL (occurred risks, superseded decisions, late prerequisites, customer-driven CRs). |
| 2 | [AI] | Draft lessons with tags and sources; check for duplicates with `find_lessons`. |
| 3 | [Code] | Redact the drafts; `propose_changes(kind=LessonDraft)`. |
| 4 | [Code] | Send the `lesson_review` card to the PM: the redacted text of each lesson, with a "share" toggle. |
| 5 | [Person] | PM unticks any lesson to keep private and taps "Share selected lessons". |
| 6 | [Code] | Role check; redact again (in case of edits); ticked lessons → Approved (approver, time) and pushed to `miles-lessons`; unticked → Rejected. |
