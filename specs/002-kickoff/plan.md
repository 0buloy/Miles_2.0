# Implementation Plan: Kickoff with past lessons

**Feature ID**: 002-kickoff | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

One agent turn reads the documents through search, drafts the records and links, adds
lesson-based items, and calls `propose_changes(kind=Kickoff)` once. Apply runs in code,
creates the Planner tasks and sets the baseline.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No task status stored | Tasks are created in Planner; only IDs + title cache are kept | ✅ |
| II | Only `approvals.apply()` writes | One Kickoff proposal; apply on Approve | ✅ |
| III | Injection and access cases | Documents are untrusted content; EV-INJ-04, EV-KO-05 | ✅ |
| IV | Steps labelled | See below | ✅ |
| V | Sources and gaps | Every requirement and risk cites a passage; unclear BOM lines go to gaps | ✅ |
| VI | 3 or fewer PM steps | 2 | ✅ |
| VII | Audit; lessons redacted | Lessons come only from the approved, redacted index | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [Code] | Check role (PM/deputy) and baseline (none). Resolve the documents; trigger ingestion if needed. |
| 2 | [AI] | `search_project_knowledge` over the proposal and BOM: scope, phases, users, products, assumptions, customer responsibilities. |
| 3 | [AI] | Draft requirements, prerequisites, milestones, risks and tasks, each with its source evidence code. |
| 4 | [AI] | `find_lessons(product_tag, phase_tag)` for each product × early phase; turn the relevant ones into prerequisites or risks. |
| 5 | [AI] | Build links using temporary refs (`new:1` …) and call `propose_changes(kind=Kickoff)`. |
| 6 | [Code] | Validate ops and `LINK_RULES`; every task op must have at least one link (FR-KO-004); store the CR; send the card. |
| 7 | [Person] | PM unticks sections if needed, then taps Approve. |
| 8 | [Code] | Apply the selected sections in one transaction: records → links → Planner tasks (with *Why* note) → `task` rows → baseline. A Planner failure rolls back the SQL part and deletes the tasks already created. |

## Planner layout

- Buckets: one per proposal phase (e.g. *Design*, *Build*, *Test*, *Deploy*), created if
  missing.
- Each milestone is a Planner task titled `◆ <milestone name>` in its phase bucket. Its
  ID is stored on `milestone.planner_task_id`, and the PM sets the date in Planner.
- *Why* note format (the first lines of the task description):
  ```
  Why: REQ-004 Single sign-on for all users
  Also: PRE-007 Customer provides IdP metadata (from LES-0007)
  — added by Miles, CR-001. Edit freely below this line.
  ```

## Prompt notes (in `agent/instructions.md`)

- Extract only what the documents state; put assumptions in `gaps`.
- Requirement titles start with a verb or capability ("Single sign-on for all users").
- Prefer fewer, larger tasks (one to five days of work). Do not schedule dates.
