# Feature Specification: Close-out lesson drafting

**Feature ID**: 007-closeout-lessons
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Later (specified now, built after the hackathon)
**Input**: Brief v0.6 §3 (PMO needs lessons they can trust), §9 (lessons PMO-approved with customer details removed); `docs/CONCEPT-REVIEW.md` §4.
**Depends on**: [000-platform](../000-platform/spec.md), [006-change-log](../006-change-log/spec.md)

At the end of a project, Miles drafts lessons from what actually happened: customer
changes, risks that occurred, decisions that were reversed, and prerequisites added late.
The PM reviews them, customer details are removed in code, and the PMO approves them for
all projects. Over time, this replaces the hackathon's prepared lessons set.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - PM gets draft lessons at close-out (Priority: P1)

**PM steps**: 2. (1) *"@Miles, close out Phoenix"*. (2) Tap Approve on the drafts (or
untick some).

**Acceptance Scenarios**:
1. **Given** Phoenix had a risk that occurred and a prerequisite added after the
   baseline, **When** the PM asks for a close-out, **Then** Miles drafts at least one
   lesson for each, with context, what happened, a recommendation, tags and sources.
2. **Given** the PM approves, **Then** the lessons are saved as PMReviewed and redacted,
   and a review card goes to the PMO.

---

### User Story 2 - PMO approves for all projects (Priority: P1)

**PMO steps**: 1 (tap "Approve for all projects" or "Keep private").

**Acceptance Scenarios**:
1. **Given** a redacted lesson, **When** the PMO approves, **Then** it becomes Approved and
   is indexed in `miles-lessons`, and kickoffs (`002`) can use it.
2. **Given** the PMO keeps it private, **Then** it stays Rejected and is never returned
   by `find_lessons`.

### Edge Cases

- Redaction finds no customer terms configured: the PM is warned on the draft card, and
  the PMO card says "no customer terms configured".
- A lesson duplicates an approved lesson (same tags and a similar recommendation): Miles
  proposes adding evidence to the existing lesson instead of creating a new one.
- The project has no applied changes and no occurred risks: Miles says there is little to
  learn from the records and offers a short free-text lesson the PM can dictate.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-CLO-001**: Only the PM or deputy MAY start a close-out.
- **FR-CLO-002**: Miles MUST draft lessons from: Applied customer-driven changes, risks
  with status Occurred, decisions Superseded or Reversed, prerequisites created after the
  baseline, and Red readiness results recorded during the project.
- **FR-CLO-003**: Each lesson MUST have context, what happened, a recommendation, product,
  phase and issue-type tags, and source codes.
- **FR-CLO-004**: Before the PMO sees a lesson, code MUST replace the customer terms
  (`project.customer_terms`), email addresses, phone numbers and project member names with
  placeholders (`src/miles_service/redaction.py`), and set `redacted = 1`.
- **FR-CLO-005**: PM approval (`LessonDraft`) MUST set the lessons to PMReviewed and send
  a `LessonShare` proposal to the PMO. Only the PMO's approval MAY set Approved.
- **FR-CLO-006**: Approved lessons MUST be indexed in `miles-lessons`. Rejected lessons
  MUST never be returned by `find_lessons`.

## Success Criteria *(mandatory)*

- **SC-CLO-01**: On the fixture, every occurred risk and late prerequisite gives at least
  one draft lesson.
- **SC-CLO-02**: 0 customer terms survive redaction on the fixture (CHK-16).
