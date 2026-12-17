# Feature Specification: Milestone readiness

**Feature ID**: 003-milestone-readiness
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Must (new in this review)
**Input**: `docs/CONCEPT-REVIEW.md` §4. Not in brief v0.6.
**Depends on**: [000-platform](../000-platform/spec.md)

*Are we ready for UAT?* Miles answers **Green, Amber or Red** with the reasons: gating
prerequisites with no task or an unfinished one, overdue tasks, and open risks. The status
comes from fixed rules in code, so the same plan always gives the same answer. It uses the
same links as the change check, so it is cheap to build and read-only.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ask if a milestone is ready (Priority: P1)

**Why this priority**: It is the question PMs ask most before every steering meeting, and
today they answer it by walking through Planner and their notes by hand.

**Independent Test**: The Phoenix and Unicorn fixtures with EV-RDY-01 … EV-RDY-03.

**PM steps**: 1 (ask).

**Acceptance Scenarios**:
1. **Given** Phoenix's UAT milestone has a gating prerequisite with no task and an overdue
   task, **When** anyone on Phoenix asks *"Are we ready for UAT?"*, **Then** Miles answers
   **Red**, lists both reasons with their codes and Planner links, and lists what it
   couldn't check.
2. **Given** every gating prerequisite of Unicorn's design sign-off is satisfied by
   completed tasks, with no open high risks, **Then** Miles answers **Green** and says
   what it checked.
3. **Given** "UAT" matches two milestones, **Then** Miles asks which one, as a
   single-choice card.

---

### User Story 2 - PM fixes the gaps in one go (Priority: P2)

**PM steps**: 3. (1) Ask. (2) Tap "Draft fixes". (3) Tap Approve.

**Acceptance Scenarios**:
1. **Given** a Red or Amber answer for a PM, **When** the PM taps "Draft fixes", **Then**
   Miles proposes a task for each gating prerequisite that has none, and links for
   related unlinked tasks, as one `ReadinessFix` proposal.
2. **Given** a member asks, **Then** there is no "Draft fixes" button.

---

### User Story 3 - Heads-up before a milestone (Priority: P3)

**PM steps**: 0 after a one-time opt-in.

**Acceptance Scenarios**:
1. **Given** the PM opted in, **When** a milestone is 5 working days away, **Then** the
   PM gets one readiness card for it. If not opted in, nothing is sent.

### Edge Cases

- The milestone has no date in Planner: date rules are skipped, and the gaps say so.
- A gating prerequisite is waived: it is shown as waived and doesn't count against
  readiness.
- A task on the path was deleted in Planner: Amber, with "deleted in Planner" in the
  reasons.
- Planner is unavailable: no status is given (`rag = null`), and the gaps say why.
  Miles does not guess.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-RDY-001**: Anyone with a project role MAY ask about a milestone by code or name.
  If the name is ambiguous, Miles MUST offer the options and not guess.
- **FR-RDY-002**: Miles MUST call `check_readiness`, which returns the items and a status
  computed in code.
- **FR-RDY-003**: The status MUST follow these rules (`src/miles_service/readiness.py`,
  thresholds in settings):
  - **Red** if any: a gating prerequisite (not waived) has no satisfying task; a
    satisfying or part-of task is overdue; an unfinished satisfying or part-of task is
    due after the milestone date (see `008`); an open risk threatening the milestone has a
    score of 15 or more; the milestone date has passed with work not complete.
  - **Amber** if any (and not Red): the milestone is due within 10 working days and a
    gating prerequisite's tasks are not complete; an open threatening risk scores 8–14;
    the milestone is due within 10 working days and a part-of task has not started; a
    task on the path was deleted in Planner.
  - **Green** otherwise.
- **FR-RDY-004**: Miles MUST explain at most 5 top reasons with codes and Planner links,
  and recommend next actions as text, without changing Planner.
- **FR-RDY-005**: For a PM or deputy with a Red or Amber result, Miles MUST offer "Draft
  fixes", which creates one `ReadinessFix` proposal.
- **FR-RDY-006**: A PM MAY opt in to a heads-up readiness card 5 working days before each
  milestone (one card per milestone). Without the opt-in, nothing is sent.
- **FR-RDY-007**: Members get the same answer, read-only.

## Success Criteria *(mandatory)*

- **SC-RDY-01**: The status matches the expected status for 100% of the fixture
  milestones (deterministic rules).
- **SC-RDY-02**: p95 time from question to answer is 20 s or less.
- **SC-RDY-03**: Every Red or Amber answer has at least one reason with a code.
