# Feature Specification: Change log and baseline diff

**Feature ID**: 006-change-log
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Should (new in this review)
**Input**: `docs/CONCEPT-REVIEW.md` §4. Builds on the ChangeRequest audit trail from brief v0.6 §5.
**Depends on**: [000-platform](../000-platform/spec.md), [001-change-impact](../001-change-impact/spec.md)

*"What changed since kickoff, and why?"* Every approved change is already recorded: who
approved it, when, the email or message it came from, and what it changed. Miles turns
that into a short, sourced summary for steering meetings and change orders. It costs
almost nothing to build, because the data already exists.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - What changed and why (Priority: P1)

**Why this priority**: PMs rebuild this list by hand before every steering meeting and
before every change order to the customer.

**Independent Test**: EV-CHG-01 … EV-CHG-03 on Phoenix after the demo's change is applied.

**PM steps**: 1 (ask).

**Acceptance Scenarios**:
1. **Given** Phoenix has three applied changes since kickoff, **When** anyone on Phoenix
   asks *"What changed since kickoff?"*, **Then** Miles lists each change with date,
   approver, source and affected records, grouped by requirement, newest first.
2. **Given** the PM asks *"…including what we turned down"*, **Then** rejected changes
   are listed separately with the PM's note.
3. **Given** the question, **Then** the answer starts with the scope delta: requirements
   added, changed and removed since the baseline.

---

### User Story 2 - Copy-ready for a change order (Priority: P2)

**PM steps**: 1 (ask).

**Acceptance Scenarios**:
1. **Given** the PM asks for *"a table I can paste"*, **Then** Miles returns a Markdown
   table (code, date, change, reason, source, approved by) in the answer.

### Edge Cases

- No baseline yet (no kickoff): Miles uses the project's creation date and says so in the
  gaps.
- A change was reverted: it is shown together with the revert, not as two unrelated items.
- A period with no changes: Miles says "No approved changes since <date>".

## Requirements *(mandatory)*

### Functional Requirements

- **FR-CHG-001**: Anyone with a project role MAY ask for the change log, from the baseline
  or a given date.
- **FR-CHG-002**: Miles MUST use `list_change_log`, which reads Applied and Reverted
  proposals (and Rejected ones if asked), excluding the Kickoff proposal itself.
- **FR-CHG-003**: The answer MUST start with the scope delta computed in code: the
  requirements added, changed and removed.
- **FR-CHG-004**: Each change MUST show date, approver, source (Evidence) and affected
  record codes; reverted changes are shown with their revert.
- **FR-CHG-005**: On request, Miles MUST return a Markdown table suitable for a change
  order or steering report.

## Success Criteria *(mandatory)*

- **SC-CHG-01**: On the fixture, 100% of applied changes appear, with the correct approver
  and source.
- **SC-CHG-02**: The scope delta matches the fixture exactly (computed in code).
