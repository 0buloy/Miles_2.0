# Feature Specification: Close-out lesson drafting

**Feature ID**: 007-closeout-lessons
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Later (specified now, built after the hackathon)
**Input**: Brief v0.6 §3 (lessons people can trust), §9 (lessons approved, with customer details removed); `docs/CONCEPT-REVIEW.md` §4. Constitution 1.1.0: there is no PMO role; the PM approves sharing.
**Depends on**: [000-platform](../000-platform/spec.md), [006-change-log](../006-change-log/spec.md)

At the end of a project, Miles drafts lessons from what actually happened: customer
changes, risks that occurred, decisions that were reversed, and prerequisites added late.
Customer details are removed in code before the PM sees them, and the PM picks which
lessons to share with all projects, in one approval. Over time, this replaces the
hackathon's prepared lessons set.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - PM drafts and shares lessons at close-out (Priority: P1)

**PM steps**: 2. (1) *"@Miles, close out Phoenix"*. (2) Tap "Share selected lessons" on
the card (after unticking any lesson to keep private).

**Acceptance Scenarios**:
1. **Given** Phoenix had a risk that occurred and a prerequisite added after the
   baseline, **When** the PM asks for a close-out, **Then** Miles drafts at least one
   lesson for each, with context, what happened, a recommendation, tags and sources.
2. **Given** the card shows the redacted drafts, **When** the PM taps "Share selected
   lessons", **Then** the ticked lessons become Approved (approver = the PM) and are
   indexed in `miles-lessons`, so kickoffs (`002`) in any project can use them.
3. **Given** the PM unticks a lesson or taps "Keep all private", **Then** that lesson is
   saved as Rejected and is never returned by `find_lessons`.
4. **Given** a Member of the project, **When** they open the card, **Then** they see it
   read-only and cannot share.

### Edge Cases

- Redaction finds no customer terms configured: the card warns the PM ("no customer terms
  configured, check the text before sharing").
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
- **FR-CLO-004**: Before the PM sees the draft card, code MUST replace the customer terms
  (`project.customer_terms`), email addresses, phone numbers and project member names with
  placeholders (`src/miles_service/redaction.py`), and set `redacted = 1`.
- **FR-CLO-005**: The PM's (or deputy's) approval of the `LessonDraft` proposal MUST
  redact the text again (in case of edits), set the ticked lessons to Approved with the
  PM as approver, and set the unticked ones to Rejected. Nothing else MAY set Approved.
- **FR-CLO-006**: Approved lessons MUST be indexed in `miles-lessons`. Rejected lessons
  MUST never be returned by `find_lessons`.

## Success Criteria *(mandatory)*

- **SC-CLO-01**: On the fixture, every occurred risk and late prerequisite gives at least
  one draft lesson.
- **SC-CLO-02**: 0 customer terms survive redaction on the fixture (CHK-16).
