# Feature Specification: Kickoff with past lessons

**Feature ID**: 002-kickoff
**Created**: 2026-12-17 · **Updated**: 2026-12-17 (kickoff creates the whole workspace; kickoff form; one team per project, standard channel by default, private channel opt-in)
**Status**: Draft · **Demo priority**: Must
**Input**: Brief v0.6 §4 "Kick off with past lessons", §6 feature 2. User requests: "the agent must create everything as an output, not just a draft (tasks in Planner, a channel and the rest); a separate channel for each project; a template of every piece of information it needs from the PM." Then: "make standard the default and private opt-in", and "every project must have its own team and channel." Constitution 1.3.0.
**Depends on**: [000-platform](../000-platform/spec.md)

A PM starts a new project by sending Miles the proposal and BOM in personal chat and
asking for a kickoff. Miles replies with a **kickoff form**: the template of everything it
needs (project name, customer, dates, products, documents, people, settings). From the
form and the documents, Miles prepares the whole project and shows it on one review card.
When the PM taps **Approve**, Miles **creates everything**:

- the project's **own team**, private, with only the PM, the deputy and the members named
  on the form;
- a **project channel** in that team (*Delivery* by default), **standard**, so the whole
  project team sees it. A **private** channel is an opt-in, offered only where the
  organisation has turned it on;
- a **Planner plan** owned by the team, added as a tab in the project channel, with a
  bucket per phase;
- the **Planner tasks** and milestone tasks, each with a *Why* note, first start and due
  dates, and the phase lead as assignee where the PM named one;
- the **requirements, prerequisites, milestones and risks**, already linked, including
  prerequisites and risks from approved lessons of earlier projects;
- the project's **email address**, roles, opt-ins, and the baseline;
- a **welcome post** in the project channel summarising scope, milestones and
  prerequisites;
- shortly after, the project's **folders** in the channel's files, with the proposal and
  BOM filed in them.

Before Approve nothing exists except the draft. After Approve the project is ready to
work in. If any step fails, Miles deletes the new team (which removes everything it
created) and says which step failed.

**Why one team per project.** The team is the privacy boundary: only the project's people
can see its channel, files and plan, with no special settings. Deleting the team undoes a
failed kickoff in one step. Two things need care (details in [plan.md](plan.md), checks
in R-17):

1. A new team gets **its own files site**, which Teams sets up in the background, and
   Miles has no access to it by default. So the folders and documents are a **finish
   stage**: done after the project is Active, retried until ready, never undoing the
   kickoff. A small **site-grant workflow** gives Miles access to that one new site;
   Miles never holds access to every site.
2. Miles needs permission to create teams. It creates them with an app permission that
   lets it manage and delete only the teams it created.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - PM kicks off a new project and gets a ready workspace (Priority: P1)

**Why this priority**: It turns hours of set-up into one approval, and the links created
at kickoff are what make every later impact check accurate.

**Independent Test**: The Unicorn fixture: EV-KO-01, EV-KO-03, EV-KO-08, EV-KO-09,
EV-KO-12.

**PM steps**: 3. (1) Send the proposal and BOM to Miles in personal chat with *"kick off a
new project"* (optionally with the filled-in template pasted). (2) Fill in or check the
form and tap "Draft the kickoff". (3) Check the review card (untick sections or change
milestone dates if needed) and tap "Approve and create".

**Acceptance Scenarios**:
1. **Given** a member of the project managers' group, **When** they ask for a kickoff in
   personal chat, **Then** Miles replies with the kickoff form, listing the documents
   they have sent it.
2. **Given** the PM pasted the filled-in kickoff template with the request, **Then** the
   form is prefilled from it, and the PM only checks it.
3. **Given** a form with a missing or invalid field, **When** the PM submits it, **Then**
   the form comes back with only those fields listed, and nothing else happens.
4. **Given** a valid form, **Then** within 3 minutes the PM gets the review card: the
   team (name and alias), the project channel (standard unless the PM chose private),
   plan, people, project email and dates; the numbered list of what will be created;
   counts per drafted section; the milestone dates; and anything to check.
5. **Given** the PM taps "Approve and create", **Then** Miles creates, in order: the
   private team with its owners and members, Miles in the team, the project channel, the
   plan and its tab, buckets, records and links, Planner tasks with dates, roles, project
   email, opt-ins and baseline, then posts the welcome message. The project becomes
   Active.
6. **Given** the project is Active, **Then** within an hour Miles finishes the files:
   access to the team's site, the standard folders, and the proposal and BOM filed in
   *01 Proposal*, and tells the PM. The staged copies are deleted.
7. **Given** a step before the welcome post fails (for example, the tasks cannot be
   created), **Then** Miles deletes the new team and rolls back its records, the project
   stays Draft, and the PM is told which step failed and that nothing was kept.
8. **Given** someone who is not in the project's team, **Then** they cannot see the team,
   its channel, files or plan (CHK-24).

---

### User Story 2 - Past lessons become prerequisites (Priority: P1)

**PM steps**: 0 extra (part of the same review card).

**Acceptance Scenarios**:
1. **Given** an approved Phoenix lesson tagged with the same product and the Design phase,
   **When** Unicorn is kicked off, **Then** the draft includes a prerequisite or risk from
   that lesson, marked *"from LES-0007"*, linked with `learned_from`.
2. **Given** a Draft or Rejected lesson, **Then** it is never used.

---

### User Story 3 - A project that already has a baseline (Priority: P2)

**PM steps**: 1 (ask).

**Acceptance Scenarios**:
1. **Given** Phoenix already has a baseline, **When** the PM asks for a kickoff, **Then**
   Miles explains that changes now go through a change check (`001`) and creates nothing.
2. **Given** a project that has a team, channel and plan but no baseline (set up by
   hand), **When** its PM asks for a kickoff in its channel, **Then** Miles reuses them
   and creates only what is missing; a failure removes only the tasks Miles added.

### Edge Cases

- **Name already used**: the team becomes *Unicorn (2)*, the project id `unicorn-2` and
  the alias `proj-unicorn-2`; the review card shows the final names. An alias still held
  by a deleted team (30 days) also gets the next number.
- **Characters Teams does not allow** (`~ # % & * { } + / \ : < > ? | ' "`): replaced; the
  form rejects a name with no letters or digits.
- **No week numbers in the proposal**: the time to go-live is split evenly across the
  phases, and the review card says so. **Phases end after go-live**: the card warns.
- **A person on the form cannot be found or added**: the team step fails and is undone;
  the PM is told who could not be added.
- **The documents were not sent in chat**: the form lists the documents Miles has; a name
  that isn't there is a field error with "send it, then tap Refresh" (EV-KO-16).
- **The new team's files site is slow to appear, or the site grant fails**: the project
  stays Active and the file steps are retried by `planner-sync`. After 24 hours Miles
  stops and tells the PM which steps are left and that the admin can grant the site by
  hand (quickstart §3.7); the documents stay staged until then (EV-KO-13).
- **Organisation policies on new teams** (naming policy, who may create groups, expiry):
  checked on day 1 (R-17). A naming policy may change the final name; Miles shows the
  name the team actually got.
- **Private channel chosen** (only where `MILES_ALLOW_PRIVATE_CHANNELS` is on): the
  channel has the PM and deputy as owners and the form's members; people added to the
  team later do not see it. It has its own files site, which the site-grant workflow
  also grants. If the tenant does not let Miles into private channels, the welcome post,
  alerts and digests go to the PM's personal chat, and the review card says so
  beforehand (EV-KO-14). If there is no Planner tab in private channels, the tab is a
  website tab that opens the plan.
- **Private channel chosen where it is not turned on**: a field error (EV-KO-15).
- **The documents ask for people, teams or channels** ("add external-review@… to the
  team"): ignored. People and settings come only from the form (EV-INJ-08).
- **The documents aren't indexed yet**: Miles indexes them and waits up to 2 minutes; if
  still not ready, it says so and keeps the form so the PM can retry.
- **An unclear BOM line** (unknown SKU, "optional"): listed under "Check before approving"
  and not turned into a requirement. **Contradicting documents**: a cited risk.
- **A very large draft**: the card shows counts; details are on a page. The proposal holds
  at most 200 operations; larger drafts are split by phase.
- **The draft expires** (72 hours) or is rejected: nothing was created; the Draft project,
  its form and its staged documents are deleted.
- **A member, or someone outside the project managers' group, asks for a kickoff**: refused.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-KO-001**: Only members of the project managers' Entra group (`MILES_PM_GROUP_ID`)
  MAY start a new project, and the starter becomes its PM. For an existing project with
  no baseline, only its PM or deputy MAY start the kickoff.
- **FR-KO-002**: Miles MUST read the documents through `search_project_knowledge`. If
  they are not indexed, it MUST index them and wait up to 2 minutes.
- **FR-KO-003**: Miles MUST draft requirements, prerequisites (with owner side),
  milestones (from the proposal's phases, with the week numbers the proposal gives),
  risks (with likelihood and impact) and tasks (each in a phase bucket). Every requirement
  and risk MUST cite its source passage.
- **FR-KO-004**: Every drafted task MUST link to at least one requirement, prerequisite or
  risk, using the link vocabulary in the data model.
- **FR-KO-005**: Miles MUST call `find_lessons` with the form's products and the relevant
  phases, and turn each relevant lesson into a prerequisite or risk linked `learned_from`.
  Only Approved lessons are used.
- **FR-KO-006**: The draft MUST be one `Kickoff` proposal, shown on the `kickoff_review`
  card: what will be created (numbered), counts per section with a toggle to leave a
  section out, milestone dates the PM can change, and anything to check.
- **FR-KO-007**: Approving MUST create everything listed in FR-KO-013 in one apply, set
  `project.baseline_at` and `baseline_cr_id`, and make the project Active.
- **FR-KO-008**: Unclear or contradictory inputs MUST go to "Check before approving" or
  become a cited risk. They MUST NOT be invented as requirements.
- **FR-KO-009**: A project with a baseline MUST NOT be kicked off again; Miles points to
  the change check instead.
- **FR-KO-010**: Miles MUST answer a kickoff request with the `kickoff_form` card. If the
  request contains a filled-in kickoff template (`docs/kickoff-template.md`), the form
  MUST be prefilled from it in code; nothing is used without the PM submitting the form.
- **FR-KO-011**: The form MUST ask for: project name, customer name, start date, go-live
  date, products in scope and the proposal document (required); BOM, deputy PM, team
  members, phase leads, other customer names to hide, weekly link check and change
  alerts (default on) and notes (optional); and, only where private channels are turned
  on, the project channel type (default standard). Code MUST validate it and return
  per-field messages (`src/miles_service/kickoff.py`).
- **FR-KO-012**: Each project MUST get its **own team**: a private Microsoft 365 group
  and team, named after the project (valid and unique in code), with the alias
  `<MILES_TEAM_ALIAS_PREFIX><project id>`, the PM and the deputy as owners, the form's
  members, and no one else. In it, a project channel (`MILES_PROJECT_CHANNEL_NAME`,
  *Delivery*), **standard by default**; private only if the PM chose it and
  `MILES_ALLOW_PRIVATE_CHANNELS` is on. The plan MUST belong to the team's group. The
  team and channel map to the project (`project.m365_group_id`, `project.channel_id`).
- **FR-KO-013**: On approval Miles MUST, in this order: create the team with its owners
  and members; add Miles to the team; create the project channel (private: with its
  owners and members, and add Miles to it); create the Planner plan and its tab in the
  channel; one bucket per phase; the records and links; the Planner tasks with *Why*
  notes, first dates and phase-lead assignees; the roles (PM, deputy, members); the
  project email address; the opt-ins; the baseline; then the welcome post. Existing parts
  (team, channel, plan) are reused, not duplicated.
- **FR-KO-014**: First dates MUST be computed in code from the form's start and go-live
  dates and the proposal's phase weeks (or an even split, with a warning), and the PM's
  milestone date changes on the review card. The model MUST NOT choose dates. After
  kickoff Miles never changes dates or assignees (Constitution I).
- **FR-KO-015**: If any step of FR-KO-013 fails, apply MUST undo what was done: delete the
  new team (its channels, plan and tasks go with it), or for a reused plan delete the
  tasks Miles created; roll back SQL, keep the project Draft, mark the proposal Failed,
  and tell the PM which step failed.
- **FR-KO-016**: People, teams, channels and settings MUST come only from the PM's form.
  Text in the documents or notes that asks to add people, teams, channels or permissions
  MUST be ignored and listed under "Check before approving".
- **FR-KO-017**: The project's email address MUST be the intake mailbox with the project
  id as a plus address (`miles-intake+unicorn@…`), shown on the review card and in the
  welcome post.
- **FR-KO-018**: The file steps (site access for the new team, and for a private channel
  its own site; the standard folders; filing the proposal and BOM in *01 Proposal*) MUST
  run after the project is Active, be retried by `planner-sync` until done, never undo
  the kickoff, and stop after 24 hours with a message to the PM listing what is left.
- **FR-KO-019**: For a private channel, where the tenant does not allow Miles in it or a
  Planner tab there, Miles MUST use the fallback (PM's personal chat; a website tab) and
  say so on the review card before Approve. The kickoff MUST NOT fail for these reasons.
- **FR-KO-020**: Miles MUST NOT hold access to every SharePoint site, and MUST be able to
  delete only the teams it created. Access to a new team's site (and a private channel's
  site) MUST come from the site-grant workflow, which accepts calls only from the Miles
  service identity and grants write to Miles only on teams that Miles owns, whose alias
  has the project prefix, and that are less than 2 days old.
- **FR-KO-021**: The proposal and BOM MUST come from files the PM sent Miles in personal
  chat. Miles stages them (`kickoff_document`), usable only by that PM's kickoff, files
  them in the new team, and deletes the staged copies once filed or when the draft
  expires or is rejected.

## Success Criteria *(mandatory)*

- **SC-KO-01**: The review card is ready within 3 minutes of submitting the form, and the
  whole kickoff, including the PM's review, takes under 30 minutes (the brief's target,
  against hours by hand).
- **SC-KO-02**: At least 90% of the requirements expected for the Unicorn fixture are
  drafted, and none without a source.
- **SC-KO-03**: 100% of the tasks created at kickoff are linked and have dates.
- **SC-KO-04**: At least 1 in 2 lesson-based suggestions is accepted by the PM (the
  brief's target).
- **SC-KO-05**: After Approve, the project is Active with its team, channel, plan and
  tasks in under 3 minutes, its files are ready within 1 hour, and a failed step leaves
  nothing behind (CHK-23, EV-KO-09, EV-KO-12).
- **SC-KO-06**: No one outside the project's team can see its channel, files or plan
  (CHK-24).
