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
   the steps in order and undoes them if one fails. The file steps run afterwards as the
   *finish stage* (`approvals.finish()`, called by `planner-sync`), because a private
   channel's files site appears only after the channel exists.

Project channels are **private by default** (user decision, 2026-12-17). Standard stays an
option on the form for teams that want everyone in the delivery team to see a project.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No task status stored | Tasks are created in Planner with first dates and phase leads (the 1.3.0 kickoff exception); Miles keeps only IDs and title cache and never changes dates or assignees afterwards | ✅ |
| II | Only `approvals.apply()` writes | Nothing is created before Approve; the Draft project row holds only the form and the PM role. The finish stage is `approvals.finish()`, which runs only the remaining steps of an Applied Kickoff proposal | ✅ |
| III | Injection and access cases | Documents are untrusted; people and channels come only from the form (FR-KO-016, EV-INJ-04, EV-INJ-08); starting a project needs the PM group (EV-KO-07) | ✅ |
| IV | Steps labelled | Form, names, dates, steps and rollback are code; only the draft is AI (below) | ✅ |
| V | Sources and gaps | Every requirement and risk cites a passage; unclear lines go to "Check before approving" | ✅ |
| VI | 3 or fewer PM steps | 3: ask, form, approve | ✅ |
| VII | Audit; least privilege | The proposal stores the form and workspace plan; `before_after` lists every created resource; new Graph permissions are listed in `000-platform/plan.md`; Miles never gets access to every site: the site-grant workflow grants one private channel site at a time (FR-KO-020, CHK-25) | ✅ |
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

Apply stage (one Approve; any failure undoes the steps already done, newest first):

| # | Step | Graph / SQL | Undo if a later step fails |
|---|---|---|---|
| 1 | People | `POST /teams/{delivery}/members` for the PM, deputy and members not yet in the team (a private channel's people must be team members) | Remove the people Miles added |
| 2 | Channel | `POST /teams/{delivery}/channels` with `membershipType: private`, the PM and deputy as owners and the members in the same request (standard: no members) | Delete the channel |
| 3 | Miles in the channel | Private only: add the Miles app to the channel (R-17). Not allowed in the tenant → record the fallback (personal chat), no failure | With the channel |
| 4 | Plan + tab | Private: `POST /planner/rosters`, add the channel's people, then `POST /planner/plans` with the roster as container (R-17). Standard: the delivery team's group as container. Then `POST …/channels/{id}/tabs`: Planner tab, or a website tab that opens the plan | Delete the roster and plan (the tab goes with the channel) |
| 5 | Buckets | `POST /planner/buckets`, one per phase, in phase order | With the plan |
| 6 | Records and links | One SQL transaction, kept open until step 11 | SQL rollback |
| 7 | Tasks | `POST /planner/tasks` with bucket, `startDateTime`, `dueDateTime`, phase-lead assignment; then the *Why* note in the details | Delete the tasks Miles created |
| 8 | Roles | `project_role`: PM, deputy, members | SQL rollback |
| 9 | Project email | `project.intake_address = miles-intake+<id>@…` | SQL rollback |
| 10 | Opt-ins | `conversation_ref` for the PM: digest and alerts as chosen | SQL rollback |
| 11 | Baseline, commit | `baseline_cr_id`, `baseline_at`; project Active; SQL commit; `before_after` lists every created resource ID; `kickoff_finish` row with the finish steps | – |
| 12 | Welcome post | Bot message in the new channel (or the PM's personal chat, step 3 fallback): scope, milestones with dates, customer prerequisites, project email, how to ask Miles, and "files are being set up" | Not undone (a failed post is retried, not a failed kickoff) |

Finish stage (`approvals.finish()`, called by `planner-sync` every 15 minutes for
projects with open `kickoff_finish` steps; never undoes the kickoff):

| # | Step | Graph | When it cannot run yet |
|---|---|---|---|
| F1 | Site access | Private only: call the site-grant workflow with the channel ID | Retry next run |
| F2 | Folders | `GET /teams/{delivery}/channels/{id}/filesFolder`, then `POST /drives/{id}/items/{folder}/children` for each standard folder | 404 while Teams sets up the site → retry |
| F3 | Documents | Copy the proposal and BOM into *01 Proposal*; private: when both copies exist, delete the originals from the shared *Kickoff* folder (to the recycle bin) | Retry; originals are never deleted before their copies exist |
| – | Done | Tell the PM "Files are ready" in the channel (or personal chat) | After 24 hours: stop, tell the PM what is left and that the admin can grant the site by hand (quickstart §3.7) |

Graph calls are idempotent per proposal: each created resource ID is saved in the
proposal's progress record as soon as it exists, so a retried apply or finish skips what
is already there.

## Site-grant workflow (private channels)

Miles has `Sites.Selected` and is granted the delivery team's site once by the admin. A
private channel has its own site, created by Teams, so Miles needs one more grant per
project. Giving Miles `Sites.FullControl.All` would let it reach every site in the tenant,
so a separate, small workflow does the grant instead (`infra/main.bicep`, `site-grant`):

- A Logic App with its own managed identity, the only identity that holds
  `Sites.FullControl.All` (granted once by the admin, quickstart §3.7).
- Its HTTP trigger accepts only Entra tokens issued to the Miles service identity.
- Its only input is a channel ID. It reads the channel from the **delivery team**
  (`/teams/{delivery}/channels/{id}`), refuses anything that is not a private channel of
  that team, finds the channel's site from its files folder, and grants `write` to the
  **Miles app** only (`POST /sites/{id}/permissions`). It cannot be asked to grant another
  app or another site.
- Every call is logged in the Logic App run history (CHK-25).

## Planner layout

- One plan per project, named like the channel, added as a tab in the channel. Private
  channel: the plan's container is a Planner **roster** with the channel's people, so the
  rest of the delivery team cannot open it. Standard channel: the delivery team's group.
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
  and its SharePoint site granted to Miles (`Sites.Selected`, write). The proposal and BOM
  are uploaded to its *Kickoff* folder before the kickoff (or attached in the personal
  chat with Miles, which keeps them out of the shared folder).
- Private channel (default): Teams gives it its own site; the site-grant workflow gives
  Miles access to it (F1), then Miles creates the folders there. The copies in *01
  Proposal* are visible only to the channel's people, and the originals are removed from
  the shared *Kickoff* folder.
- Standard channel: its folder is in the team's own site, so the one grant covers every
  project, and F1 is skipped.
- Standard folders: *01 Proposal*, *02 Design*, *03 Build*, *04 Test*, *05 Handover*.

## Private channel checks (R-17)

| What | Default | Fallback, shown on the review card |
|---|---|---|
| Miles in a private channel (post, @Miles) | Added at step 3 | Posts go to the PM's personal chat; members ask Miles in personal chat |
| Planner tab in a private channel | Planner tab | Website tab that opens the plan |
| Plan visible only to the channel's people | Planner roster plan (beta) | Group plan: the whole delivery team can open it (warning) |
| Reading channel history for decision capture (`004`) | RSC on the team | Capture from the @mentioned thread only (R-09) |
| Private channel site | Site-grant workflow | Admin grants it by hand; Miles tells the PM after 24 hours |

## Prompt notes (in `agent/instructions.md`)

- Extract only what the documents state; put assumptions in `gaps`.
- Requirement titles start with a verb or capability ("Single sign-on for all users").
- Prefer fewer, larger tasks (one to five days of work). Put every task in a phase bucket.
- Give each milestone its `phase` and the proposal's `due_week` if stated. Never choose
  dates, people or channels: code does that from the form.
