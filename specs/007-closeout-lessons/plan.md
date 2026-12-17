# Implementation Plan: Close-out lesson drafting

**Feature ID**: 007-closeout-lessons | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

**Scope**: specified now, built after the hackathon. Only the redaction module
(`redaction.py`) and its tests are scaffolded now, because the prepared lessons set
also needs them.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No status reports | Lessons, not progress | ✅ |
| II | Two approvals | LessonDraft (PM) → LessonShare (PMO); a CHECK constraint stops Approved without redaction and approver | ✅ |
| III | Untrusted content | Lesson text is untrusted when reused (EV-INJ-06) | ✅ |
| IV | Redaction in code | `redaction.py` (CHK-16); the model's draft is redacted again after approval | ✅ |
| V | Sources | Each lesson lists its source codes | ✅ |
| VI | Steps | PM: 2, PMO: 1 | ✅ |
| VII | Minimise | Customer details are removed before any cross-project view | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [Code] | Role check; collect inputs with SQL (occurred risks, superseded decisions, late prerequisites, customer-driven CRs). |
| 2 | [AI] | Draft lessons with tags and sources; check for duplicates with `find_lessons`. |
| 3 | [Code] | Redact the drafts; `propose_changes(kind=LessonDraft)`. |
| 4 | [Person] | PM approves. |
| 5 | [Code] | Lessons → PMReviewed; redact again (in case of edits); create the `LessonShare` CR; send `lesson_review` cards to the PMO. |
| 6 | [Person] | PMO approves. |
| 7 | [Code] | Lesson → Approved (approver, time); push to `miles-lessons`. |
