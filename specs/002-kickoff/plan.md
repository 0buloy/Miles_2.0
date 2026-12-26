# Implementation Plan: Kickoff with past lessons

**Feature ID**: 002-kickoff | **Spec**: [spec.md](spec.md) | **Platform**: [000-platform/plan.md](../000-platform/plan.md)

## Summary

A kickoff has three parts, and only the middle one uses the model:

1. **Form (code).** The PM sends the proposal and BOM to Miles in personal chat; Miles
   stages them (`kickoff_document`). The kickoff form says who, when, what and which
   documents. Code validates it (`kickoff.parse_form`) and creates a *Draft* project row
   with the PM's role, so the proposal and the documents have a project to belong to.
2. **Draft (AI).** One agent turn reads the documents through search, drafts the records,
   tasks and links, adds lesson-based items, and calls `propose_changes(kind=Kickoff)`.
3. **Workspace (code).** Code turns the form into the workspace plan (team, channel,
   people, plan, buckets, dates, folders, email address: `kickoff.workspace_steps`),
   stores it on the proposal, and shows the `kickoff_review` card. On Approve,
   `approvals.apply()` runs the steps in order; if one fails it deletes the new team. The
   file steps run afterwards as the *finish stage* (`approvals.finish()`, called by
   `planner-sync`), because a new team's files site appears a few minutes after the team.

**Decisions (user, 2026-12-17)**: every project gets its own team and a project channel;
the channel is standard by default, and a private channel is an opt-in that is off until
the tenant turns it on (`MILES_ALLOW_PRIVATE_CHANNELS`). This replaces the earlier shared
"delivery team" with one channel per project.

## Constitution Check

| # | Gate | This feature | Pass |
|---|---|---|---|
| I | No task status stored | Tasks are created in Planner with first dates and phase leads (the 1.3.0 kickoff exception); Miles keeps only IDs and title cache and never changes dates or assignees afterwards | ✅ |
| II | Only `approvals.apply()` writes | Nothing is created before Approve; the Draft project row holds only the form, the PM role and the staged documents. The finish stage is `approvals.finish()`, which runs only the remaining steps of an Applied Kickoff proposal | ✅ |
| III | Injection and access cases | Documents are untrusted; people, teams and channels come only from the form (FR-KO-016, EV-INJ-04, EV-INJ-08); starting a project needs the PM group (EV-KO-07); staged documents are usable only by the PM who sent them | ✅ |
| IV | Steps labelled | Form, names, dates, steps and rollback are code; only the draft is AI (below) | ✅ |
| V | Sources and gaps | Every requirement and risk cites a passage; unclear lines go to "Check before approving" | ✅ |
| VI | 3 or fewer PM steps | 3: send the documents and ask, form, approve | ✅ |
| VII | Audit; least privilege | The proposal stores the form and workspace plan; `before_after` lists every created resource; Graph permissions are listed in `000-platform/plan.md`; Miles can delete only the teams it owns, and never gets access to every site: the site-grant service grants one new team site at a time (FR-KO-020, CHK-25) | ✅ |
| VIII | Traced | See `tasks.md` | ✅ |

## Flow

| # | Label | Step |
|---|---|---|
| 0 | [Person] | PM sends the proposal and BOM to Miles in personal chat. [Code] Miles stores each file in `kickoff_document` (PM's ID, name, hash; at most 25 MB). |
| 1 | [Code] | "Kick off a new project": check `START_PROJECT` (PM group) or, in an existing project channel, PM/deputy and no baseline. Parse a pasted template (`parse_template`) and send `kickoff_form`, prefilled, listing the PM's staged documents. "Refresh" re-sends it with newly sent files. |
| 2 | [Person] | PM fills in or checks the form and taps "Draft the kickoff". |
| 3 | [Code] | `parse_form(allow_private, attached)`; errors → the form again with messages. Valid → project id (`project_slug`), team name (`team_name`), alias (`team_alias`, checked against existing and deleted groups), channel name (`channel_name`), intake address (`intake_address_for`); insert the Draft project, the PM role and the form; attach the staged documents to the project and index them. |
| 4 | [AI] | `search_project_knowledge` over the proposal and BOM: scope, phases (with weeks), users, products, assumptions, customer responsibilities. |
| 5 | [AI] | Draft requirements, prerequisites, milestones (with `phase` and the proposal's `due_week`), risks and tasks (with a phase bucket), each with its source evidence code. |
| 6 | [AI] | `find_lessons(product_tag, phase_tag)` for each product × early phase; turn the relevant ones into prerequisites or risks. |
| 7 | [AI] | Build links with temporary refs (`new:1` …) and call `propose_changes(kind=Kickoff)`. |
| 8 | [Code] | Validate ops and `LINK_RULES`; every task linked (FR-KO-004). `schedule_phases` → phase dates; `workspace_steps` → the plan; store both in `change_request.workspace_plan`; send `kickoff_review`. |
| 9 | [Person] | PM unticks sections or changes milestone dates if needed, then taps "Approve and create". |
| 10 | [Code] | Apply (below). |

## Apply: steps and rollback

Apply stage (one Approve). Everything Miles creates is inside the new team, so if a step
fails, the undo is one call: delete the team. For a team and plan that already existed,
the undo deletes the tasks Miles created.

| # | Step | Graph / SQL | Undo if a later step fails |
|---|---|---|---|
| 1 | Team | `POST /groups` (Group.Create): Microsoft 365 group, `visibility: Private`, the alias, owners = PM, deputy and Miles's service principal, members from the form. Then `POST /teams` with `group@odata.bind` (Team.Create) and poll the async operation | Delete the group (Miles owns it) |
| 2 | Miles in the team | `POST /teams/{id}/installedApps` with Miles and its RSC permission consented (R-17) | With the team |
| 3 | Channel | `POST /teams/{id}/channels`: standard (default); private (opt-in) with the PM and deputy as owners and the members | With the team |
| 4 | Miles in the channel | Private only: add Miles to the channel (R-17). Not allowed → record the fallback (personal chat), no failure | With the team |
| 5 | Plan + tab | `POST /planner/plans` with the team's group as container; `POST …/channels/{id}/tabs`: Planner tab (private channel without one: a website tab that opens the plan) | With the team |
| 6 | Buckets | `POST /planner/buckets`, one per phase, in phase order | With the team |
| 7 | Records and links | One SQL transaction, kept open until step 12 | SQL rollback |
| 8 | Tasks | `POST /planner/tasks` with bucket, `startDateTime`, `dueDateTime`, phase-lead assignment; then the *Why* note in the details | With the team (reused plan: delete the tasks Miles created) |
| 9 | Roles | `project_role`: PM, deputy, members | SQL rollback |
| 10 | Project email | `project.intake_address = miles-intake+<id>@…` | SQL rollback |
| 11 | Opt-ins | `conversation_ref` for the PM: digest and alerts as chosen | SQL rollback |
| 12 | Baseline, commit | `baseline_cr_id`, `baseline_at`; project Active; SQL commit; `before_after` lists every created resource ID; `kickoff_finish` row with the finish steps | – |
| 13 | Welcome post | Bot message in the project channel (or the PM's personal chat, step 4 fallback): scope, milestones with dates, customer prerequisites, project email, how to ask Miles, and "files are being set up" | Not undone (a failed post is retried, not a failed kickoff) |

A deleted group stays in the directory's recycle bin for 30 days and keeps its alias, so a
retried kickoff of the same project gets the next alias (`proj-unicorn-2`).

Finish stage (`approvals.finish()`, called by `planner-sync` every 15 minutes for
projects with open `kickoff_finish` steps; never undoes the kickoff):

| # | Step | Graph | When it cannot run yet |
|---|---|---|---|
| F1 | Site access | Call the site-grant service with the team ID (and the channel ID for a private channel) | 409 while Teams sets up the site, 503 if Graph is busy → retry |
| F2 | Folders | `GET /teams/{id}/channels/{id}/filesFolder`, then `POST /drives/{id}/items/{folder}/children` for each standard folder | 404 → retry |
| F3 | Documents | Upload the staged proposal and BOM into *01 Proposal*; then delete the staged copies | Retry; staged copies are deleted only after the upload succeeds |
| – | Done | Tell the PM "Files are ready" in the channel (or personal chat) | After 24 hours: stop, tell the PM what is left and that the admin can grant the site by hand (quickstart §3.1) |

Graph calls are idempotent per proposal: each created resource ID is saved in the
proposal's progress record as soon as it exists, so a retried apply or finish skips what
is already there.

## Site-grant service

Miles has `Sites.Selected`, which gives it no access to a site until someone grants it.
Each new team has its own site, so Miles needs one grant per project. Giving Miles
`Sites.FullControl.All` would let it reach every site in the tenant, so a separate, small
service does the grant instead (`src/miles_service/site_grant.py`, `infra/main.bicep`):

- Its own web app on the same App Service plan, running the same code package, with its
  own managed identity. Its app registration (*Miles site grant*: no secret, it trusts
  that identity) is the only identity that holds `Sites.FullControl.All` (with
  `Group.Read.All`, `Channel.ReadBasic.All` and the read-only `Application.Read.All`),
  consented once in the Microsoft 365
  tenant (quickstart §3.1). Miles's web app never holds that identity.
- It accepts only Entra tokens that the Azure tenant issued to the Miles service's caller
  identity for its own audience (`api://<site-grant app id>`; `service_auth.py`).
- Its input is a team ID (and a channel ID). It grants only if the Miles app is an
  **owner** of the team's group, the alias starts with the project
  prefix (`proj-`), and the group is **less than 2 days old**. It finds the sites itself
  (the team's site; a private or shared channel's own site) and makes sure the **Miles
  app** has `write` there (`POST /sites/{id}/permissions`, skipped if already granted, so
  a retry is harmless). It cannot be asked to grant another app, an older team, or a
  team Miles did not create.
- Ownership is read from Miles's side (`GET /servicePrincipals(appId=…)/ownedObjects`,
  hence `Application.Read.All`): Microsoft documents that Graph v1.0 does not list apps
  among a group's owners, so asking the group would refuse every team.
- Answers: 200 granted; 400 not an ID; 401/403 caller refused; 403 not a new Miles team;
  409 the site is not ready; 503 Graph is busy; 502 the site-grant app has no access in the
  Microsoft 365 tenant (its consent is missing or out of date). `planner-sync` retries 409,
  502 and 503 for up to 24 hours.
  Every decision is logged to Application Insights as a security event (CHK-25).
- Why not a Logic App (the first design): with Azure and Microsoft 365 in different
  tenants, a Logic App's managed identity only gets tokens from its own (Azure) tenant,
  and Logic Apps has no documented way to trade it for a token from the other tenant
  (community reports say it can't), so it would need a secret (R-24).

## Planner layout

- One plan per project, named like the team, owned by the team's group (so only the
  project's people can open it), added as a tab in the project channel.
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

## Team, channel and folders

- Team: private, named after the project (`Project Unicorn`), alias `proj-unicorn`,
  description "Project team created by Miles (kickoff CR-001)". The *General* channel
  stays for the team's general conversation.
- Project channel: *Delivery* (`MILES_PROJECT_CHANNEL_NAME`), standard by default. It
  holds the Planner tab, the folders, the welcome post, alerts and digests, and is where
  people @Miles for decisions.
- Private channel (opt-in): only the people on the form, not people added to the team
  later. It has its own site (granted in F1 with the channel ID). Use it where the team
  also has people who should not see the delivery work, such as customer guests.
- Standard folders: *01 Proposal*, *02 Design*, *03 Build*, *04 Test*, *05 Handover*.

## Private channel checks (R-17, only where private channels are turned on)

| What | Default | Fallback, shown on the review card |
|---|---|---|
| Miles in a private channel (post, @Miles) | Added at step 4 | Posts go to the PM's personal chat; members ask Miles in personal chat |
| Planner tab in a private channel | Planner tab | Website tab that opens the plan |
| Reading channel history for decision capture (`004`) | RSC on the team | Capture from the @mentioned thread only (R-09) |
| Private channel site | Site-grant service with the channel ID | Admin grants it by hand; Miles tells the PM after 24 hours |

## Prompt notes (in `agent/instructions.md`)

- Extract only what the documents state; put assumptions in `gaps`.
- Requirement titles start with a verb or capability ("Single sign-on for all users").
- Prefer fewer, larger tasks (one to five days of work). Put every task in a phase bucket.
- Give each milestone its `phase` and the proposal's `due_week` if stated. Never choose
  dates, people, teams or channels: code does that from the form.
