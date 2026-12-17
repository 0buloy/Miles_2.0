# Feature Specification: Kickoff with past lessons

**Feature ID**: 002-kickoff
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Must
**Input**: Brief v0.6 §4 "Kick off with past lessons", §6 feature 2.
**Depends on**: [000-platform](../000-platform/spec.md)

From the proposal and the bill of materials (BOM), Miles drafts the requirements,
prerequisite checklist, risk register, milestones and Planner tasks, **already linked**.
It adds prerequisites and risks from approved lessons on earlier projects. The PM
approves once, and the project starts with every task knowing why it exists.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - PM kicks off a project from its documents (Priority: P1)

**Why this priority**: Links created at kickoff are what make every later impact check
accurate. Without them, Miles has nothing to trace.

**Independent Test**: The Unicorn seed documents with EV-KO-01 and EV-KO-03.

**PM steps**: 2. (1) *"@Miles kick off Unicorn from the proposal and BOM"*. (2) Review
the card and tap Approve, optionally unticking sections first.

**Acceptance Scenarios**:
1. **Given** the Unicorn proposal and BOM in the project site, **When** the PM asks for a
   kickoff, **Then** within 3 minutes Miles shows one proposal card with counts per section
   (requirements, prerequisites, risks, milestones, tasks) and a link to the full draft.
2. **Given** the draft, **Then** every requirement cites the document passage it came
   from, and every task is linked to the requirement, prerequisite or risk it serves.
3. **Given** the PM taps Approve, **Then** the records and links are created, the Planner
   tasks are created in phase buckets with a *Why* note, and the project's baseline is set.

---

### User Story 2 - Past lessons become prerequisites (Priority: P1)

**PM steps**: 0 extra (part of the same card).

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

### Edge Cases

- The documents aren't indexed yet: Miles triggers ingestion for that site, and if they
  still aren't ready after 2 minutes, it says so and asks the PM to try again.
- A BOM line is unclear (an unknown SKU or an "optional" item): it is listed in `gaps`
  and not turned into a requirement.
- The documents contradict each other (for example, the proposal says 200 users and the
  BOM licenses 150): Miles drafts a risk citing both passages.
- The draft is very large: the card shows counts only; details are on a page. The
  proposal holds at most 200 operations, and larger drafts are split by phase.
- A member asks for a kickoff: refused, because only the PM or deputy can start one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-KO-001**: Only the PM or deputy MAY trigger a kickoff, in a project chat or channel.
  By default it uses the documents in the project site's *Proposal* folder; named
  documents override that.
- **FR-KO-002**: Miles MUST read the documents through `search_project_knowledge`. If
  they are not indexed, it MUST trigger ingestion and wait up to 2 minutes.
- **FR-KO-003**: Miles MUST draft requirements, prerequisites (with owner side),
  milestones (from the proposal's phases), risks (with likelihood and impact) and tasks
  (with phase buckets). Every requirement and risk MUST cite its source passage.
- **FR-KO-004**: Every drafted task MUST link to at least one requirement, prerequisite or
  risk, using the link vocabulary in the data model.
- **FR-KO-005**: Miles MUST call `find_lessons` with the project's product tags and the
  relevant phases, and turn each relevant lesson into a prerequisite or risk linked
  `learned_from`. Only Approved lessons are used.
- **FR-KO-006**: The draft MUST be one `Kickoff` proposal. The card shows counts per
  section, lets the PM untick whole sections, and links to the full draft.
- **FR-KO-007**: Applying the proposal MUST create the records, links and Planner tasks
  (each with a *Why* note), and set `project.baseline_at` and `baseline_cr_id`.
- **FR-KO-008**: Unclear or contradictory inputs MUST go to `gaps` or become a cited risk.
  They MUST NOT be invented as requirements.
- **FR-KO-009**: A project with a baseline MUST NOT be kicked off again; Miles points to
  the change check instead.

## Success Criteria *(mandatory)*

- **SC-KO-01**: The draft is ready within 3 minutes of the request, and the whole kickoff,
  including the PM's review, takes under 30 minutes (the brief's target, against hours by
  hand).
- **SC-KO-02**: At least 90% of the requirements expected for the Unicorn fixture are
  drafted, and none without a source.
- **SC-KO-03**: 100% of the tasks created at kickoff are linked.
- **SC-KO-04**: At least 1 in 2 lesson-based suggestions is accepted by the PM (the
  brief's target).
