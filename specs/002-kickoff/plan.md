# Implementation Plan: Kickoff with past lessons

**Feature ID**: 002-kickoff | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

A kickoff has three parts, and only the middle one uses the model:

1. **Form (code).** The PM's kickoff form says who, when, what and where. Code validates
   it (`kickoff.parse_form`) and creates a *Draft* project row with the PM's role, so the
   proposal and the documents have a project to belong to.
2. **Draft (AI).** One agent turn reads the documents through search, drafts the records,
   tasks and links, adds lesson-based items, and calls `propose_changes(kind=Kickoff)`.
3. **Workspace (code).** Code turns the form into the workspace plan (channel, people,
   plan, buckets, dates, folders, email address: `kickoff.workspace_steps`), stores it on
   the proposal, and shows the `kickoff_review` card. On Approve, `approvals.apply()` runs
   the steps in order and undoes them if one fails.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No task status stored | Tasks are created in Planner with first dates and phase leads (the 1.3.0 kickoff exception); Miles keeps only IDs and title cache and never changes dates or assignees afterwards | ✅ |
| II | Only `approvals.apply()` writes | Nothing is created before Approve; the Draft project row holds only the form and the PM role | ✅ |
| III | Injection and access cases | Documents are untrusted; people and channels come only from the form (FR-KO-016, EV-INJ-04, EV-INJ-08); starting a project needs the PM group (EV-KO-07) | ✅ |
| IV | Steps labelled | Form, names, dates, steps and rollback are code; only the draft is AI (below) | ✅ |
| V | Sources and gaps | Every requirement and risk cites a passage; unclear lines go to "Check before approving" | ✅ |
| VI | 3 or fewer PM steps | 3: ask, form, approve | ✅ |
| VII | Audit; least privilege | The proposal stores the form and workspace plan; `before_after` lists every created resource; new Graph permissions are listed in `000-platform/plan.md` | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 1 | [Code] | "Kick off a new project": check `START_PROJECT` (PM group) or, in an existing project channel, PM/deputy and no baseline. Parse a pasted template (`parse_template`) and send `kickoff_form`, prefilled. |
| 2 | [Person] | PM fills in or checks the form and taps "Draft the kickoff". |
| 3 | [Code] | `parse_form`; errors → the form again with messages. Valid → project id (`project_slug`), channel name (`channel_name`), intake address (`intake_address_for`); insert the Draft project, the PM role and the form; index the documents. |
| 4 | [AI] | `search_project_knowledge` over the proposal and BOM: scope, phases (with weeks), users, products, assumptions, customer responsibilities. |
| 5 | [AI] | Draft requirements, prerequisites, milestones (with `phase` and the proposal's `due_week`), risks and tasks (with a phase bucket), each with its source evidence code. |
| 6 | [AI] | `find_lessons(product_tag, phase_tag)` for each product × early phase; turn the relevant ones into prerequisites or risks. |
| 7 | [AI] | Build links with temporary refs (`new:1` …) and call `propose_changes(kind=Kickoff)`. |
| 8 | [Code] | Validate ops and `LINK_RULES`; every task linked (FR-KO-004). `schedule_phases` → phase dates; `workspace_steps` → the plan; store both in `change_request.workspace_plan`; send `kickoff_review`. |
| 9 | [Person] | PM unticks sections or changes milestone dates if needed, then taps "Approve and create". |
| 10 | [Code] | Apply (below). |

## Apply: steps and rollback

| # | Step | Graph / SQL | Undo if a later step fails |
|---|---|---|---|
| 1 | Channel | `POST /teams/{delivery}/channels` (standard, or private with the PM as owner) | Delete the channel |
| 2 | People | `POST /teams/{delivery}/members` for people not yet in the team; private: channel members | Remove the people Miles added |
| 3 | Plan + tab | `POST /planner/plans` (container: the delivery team's group); `POST …/channels/{id}/tabs` (Planner tab) | Delete the plan (the tab goes with the channel) |
| 4 | Buckets | `POST /planner/buckets`, one per phase, in phase order | With the plan |
| 5 | Records and links | One SQL transaction, kept open until step 12 | SQL rollback |
| 6 | Tasks | `POST /planner/tasks` with bucket, `startDateTime`, `dueDateTime`, phase-lead assignment; then the *Why* note in the details | Delete the tasks Miles created |
| 7 | Folders + documents | `POST /drives/{id}/items/{channel folder}/children` for each standard folder; copy the proposal and BOM into *01 Proposal* | Delete the folders |
| 8 | Roles | `project_role`: PM, deputy, members | SQL rollback |
| 9 | Project email | `project.intake_address = miles-intake+<id>@…` | SQL rollback |
| 10 | Opt-ins | `conversation_ref` for the PM: digest and alerts as chosen | SQL rollback |
| 11 | Baseline | `baseline_cr_id`, `baseline_at`; project Active | SQL rollback |
| 12 | Commit | SQL commit; `before_after` lists every created resource ID | – |
| 13 | Welcome post | Bot message in the new channel: scope, milestones with dates, customer prerequisites, project email, how to ask Miles | Not undone (a failed post is retried, not a failed kickoff) |

Graph calls are idempotent per proposal: each created resource ID is saved in the
proposal's progress record as soon as it exists, so a retried apply skips what is
already there.

## Planner layout

- One plan per project, named like the channel, pinned as the channel's first tab.
- Buckets: one per proposal phase (e.g. *Design*, *Build*, *Test*, *Deploy*), in order.
- Each milestone is a Planner task titled `◆ <milestone name>` in its phase bucket, due on
  the milestone date. Its ID is stored on `milestone.planner_task_id`.
- Every other task: start = its phase start, due = its phase end; assigned to the phase
  lead if the form names one. From then on, dates and assignees belong to the PM.
- *Why* note format (the first lines of the task description):
  ```
  Why: REQ-004 Single sign-on for all users
  Also: PRE-007 Customer provides IdP metadata (from LES-0007)
  — added by Miles, CR-001. Edit freely below this line.
  ```

## Channel and folders

- The delivery team is created once by an admin (quickstart §3.5), with Miles installed
  and its SharePoint site granted to Miles (`Sites.Selected`, write).
- Standard channel (default): its folder is in the team's document library, so the one
  site grant covers every project. Private channel: Teams gives it its own site; R-17
  checks whether Miles can be granted that site and pin a Planner tab there.
- Standard folders: *01 Proposal*, *02 Design*, *03 Build*, *04 Test*, *05 Handover*.

## Prompt notes (in `agent/instructions.md`)

- Extract only what the documents state; put assumptions in `gaps`.
- Requirement titles start with a verb or capability ("Single sign-on for all users").
- Prefer fewer, larger tasks (one to five days of work). Put every task in a phase bucket.
- Give each milestone its `phase` and the proposal's `due_week` if stated. Never choose
  dates, people or channels: code does that from the form.
