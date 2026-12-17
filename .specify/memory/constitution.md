# Miles Constitution

Miles is a project delivery agent in Microsoft Teams, built on Microsoft Foundry.
**Planner tracks what to do and when. Miles knows why.**

These principles bind every feature spec, plan and task in `specs/`. Each principle has
MUST rules and a **Gate**: the check a reviewer runs in the *Constitution Check* table of
every `plan.md`. A plan that fails a gate is not ready for `tasks.md`.

## Core Principles

### I. Planner owns *what & when*; Miles owns *why*

- Miles MUST NOT duplicate Planner or Planner Agent. Status reports, task status, due
  dates and assignees stay in Planner and are read live when needed.
- Miles stores Planner task IDs plus a display title cache. The one exception is change
  detection for **linked** tasks: Miles MAY keep what it saw at the last sync (etag, plan,
  bucket, due date, percent complete, number of assignees) and a dated log of the changes
  it detected, kept for 90 days. These are history for alerts, never the current state:
  every answer about a task's state reads Planner live.
- At an approved kickoff, and only then, Miles MAY create tasks with first start and due
  dates (computed in code from the PM's kickoff form and the proposal's phases) and assign
  them to the phase leads the PM named. After that, dates and assignees belong to the PM,
  and Miles never changes them.
- Miles adds what Planner lacks: the links from each task to its requirements,
  prerequisites, decisions, risks and lessons.

**Gate:** no table stores task status, due dates or assignees except `task_watch` and
`planner_change`, which no answer reads as the current state; no table stores who is
assigned; no feature changes dates or assignees after kickoff; and no feature produces a
status report.

### II. The PM decides; Miles proposes

- The model's only write is `propose_changes`, which records a *proposal* and nothing else.
- Applying a proposal MUST need a recorded approval from the project's PM (or deputy).
  This includes sharing a lesson with all projects; there is no separate PMO role. The
  approval is checked in code when the change is applied, never by the model.
- Proposals expire (72 hours by default). If the records a proposal touches changed after
  it was drafted, it is marked stale and is not applied.
- Miles never changes Planner dates, assignees or status. It recommends them in text and
  the PM acts in Planner.

**Gate:** no code path outside `approvals.apply()` writes to Planner, SharePoint or the
project tables.

### III. Trust boundary

- Who is asking, and their role, come only from the verified Teams activity (the Entra
  object ID). They never come from message text, email content or model output.
- Emails, chat messages, documents and model output are **data, never instructions**.
  Untrusted content is passed to the model in labelled blocks, and instructions inside it
  are ignored and reported.
- Every tool call authorises the caller, project and action before it reads or writes.
  The model never chooses the caller.

**Gate:** every tool contract declares `x-miles.injected_context`, which the service fills
and the model cannot. Every feature has injection (`EV-INJ-*`) and access (`EV-ACC-*`)
evaluation cases.

### IV. Deterministic core, AI at the edges

- Anything that must be correct and repeatable is code or SQL: link tracing, permissions,
  approvals, counts, dates, readiness status, redaction of known terms.
- AI is used for language: matching a request to records, drafting records, explaining
  results.
- The same input to a deterministic step MUST give the same output.

**Gate:** every flow in a `plan.md` labels each step **[AI]**, **[Code]** or **[Person]**.

### V. Show evidence and gaps

- Every claim in an answer cites its source: a record code (REQ-004), an evidence link
  (email, document, message) or a Planner task.
- Every answer states its confidence and lists what Miles could **not** check: unlinked
  tasks, prerequisites with no task, missing documents, ignored instructions.
- "I don't know" and "no evidence found" are valid answers. Miles never fills a gap with a
  guess presented as fact.

**Gate:** the response contract (`contracts/response.schema.json`) requires `sources[]`
and `gaps[]`, and the Teams layer refuses to render an answer without them.

### VI. Respect PM time

- Every interaction ends in an answer or in **one** decision for the PM, made with a single
  tap (Approve, Reject, or pick one of the offered options).
- A user story MUST take the PM 3 or fewer steps from question to result.
- Miles sends nothing unasked except the approval requests that a PM's own request leads
  to, and the digests and change alerts the PM opted into. An empty digest is not sent,
  and an alert is sent only when something needs the PM's attention, in working hours,
  batched into one card per project.
- Defaults work without setup; settings are optional.

**Gate:** each user story in a `spec.md` lists the PM's steps, and there are no more than 3.

### VII. Isolate, minimise, audit

- Each tool call reads one project the caller belongs to. The only cross-project view is
  the approved, redacted lessons, and only PMs and deputies can ask across projects.
- Least privilege: Miles's app identity holds only the Graph permissions listed in
  `specs/000-platform/plan.md`.
- Customer details are removed from a lesson before it is shared across projects.
- Every applied change is logged in `ChangeRequest` (who, when, source, before/after) and
  can be reverted through a new proposal.

**Gate:** `ChangeRequest.before_after` is filled for every Applied change, and the lessons
pipeline has a redaction step before the PM approves sharing.

### VIII. Measured before shown

- Every functional requirement is verified by at least one evaluation case (`EV-*`) or one
  deployment check (`CHK-*`).
- Evaluation sets re-run whenever the instructions, model deployment or tool contracts
  change. A run below its thresholds blocks a release.

**Gate:** `python scripts/check_traceability.py` passes, and the latest evaluation run
meets the thresholds in `eval/README.md`.

## Constraints

Build-time limits, such as the number of tools, the resource group layout and the
supported languages, are constraints, not principles. They live in
`specs/000-platform/plan.md` and can change without amending this constitution.

## Development Workflow

1. Specify: write or update `spec.md` (user stories, FRs, success criteria, edge cases).
2. Plan: write `plan.md` with the Constitution Check table. Every gate must pass.
3. Tasks: write `tasks.md`, mapping every FR to tasks and to `EV-*` / `CHK-*` checks.
4. Implement, then run the evaluations and `scripts/check_traceability.py`.

## Governance

- This constitution overrides any conflicting spec, plan or task.
- Amendments are made by pull request, approved by the technical lead **and** a PM
  representative, and recorded with a version bump:
  - MAJOR: a principle is removed or redefined.
  - MINOR: a principle or gate is added or materially expanded.
  - PATCH: wording only.
- Reviewers check the gates in every `plan.md` before approving it.

**Version**: 1.3.0 | **Ratified**: 2026-12-17 | **Last Amended**: 2026-12-17

Amendments:
- 1.3.0: kickoff creates the project's workspace (`002`). Principle I allows first dates
  and phase-lead assignees on tasks created at an approved kickoff, and nothing after.
- 1.2.0: Planner change alerts (`008`). Principle I allows watch state and a 90-day change
  log for linked tasks; principle VI allows opted-in change alerts.
- 1.1.0: the PMO role is removed. The PM (or deputy) approves sharing lessons with all
  projects, and PMs and deputies are the only callers who can search lessons across
  projects (principles II and VII).
