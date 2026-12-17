# Feature Specification: Weekly link check (unlinked-task digest)

**Feature ID**: 005-unlinked-digest
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Should (new in this review)
**Input**: Brief v0.6 §9 risk "Links are incomplete, so impact misses items"; `docs/CONCEPT-REVIEW.md` §4.
**Depends on**: [000-platform](../000-platform/spec.md)

People add tasks straight into Planner. Those tasks have no "why", so a change check
cannot see them. Once a week, Miles sends each opted-in PM **one** card listing the tasks
with no reason, with a suggested link for each. The PM ticks the right ones and approves
them in one go. If everything is linked, no card is sent.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Weekly card with suggested links (Priority: P1)

**Why this priority**: Every other feature is only as good as the links. This keeps
them healthy for about a minute of the PM's time a week.

**Independent Test**: EV-DIG-01 … EV-DIG-03 on the Phoenix fixture.

**PM steps**: 2. (1) Tick or untick the suggestions. (2) Tap "Propose selected links",
then Approve on the proposal card that follows. *(The tick and the tap count as one step;
Approve is the second.)*

**Acceptance Scenarios**:
1. **Given** 3 Phoenix tasks were added directly in Planner this week, **When** the
   Monday digest runs, **Then** the PM gets one card listing them, each with a suggested
   link (for example *TSK-041 → implements → REQ-004 (high)*). High-confidence
   suggestions are pre-ticked.
2. **Given** the PM taps "Propose selected links", **Then** a `LinkSuggestion` proposal is
   created and Approve adds the links.
3. **Given** every task is linked and nothing else needs a look, **Then** no card is sent.
4. **Given** a task deleted in Planner still has links, **Then** it appears under "Also
   needs a look".

---

### User Story 2 - Opt in or out in one tap (Priority: P2)

**PM steps**: 1 (one tap to opt in or out).

**Acceptance Scenarios**:
1. **Given** the app is installed for a PM, **Then** the welcome card asks once whether to
   turn on the weekly link check (default suggestion: on).
2. **Given** the PM taps "Stop weekly checks" on any digest, **Then** no more digests are
   sent for that project.

### Edge Cases

- No good suggestion for a task: it is listed with "no suggestion, link it when you have
  a moment", unticked.
- More than 10 unlinked tasks: the 10 oldest are shown, plus "and N more".
- The PM ignores the digest: nothing else happens (no reminders). Next week's digest
  replaces it.
- A suggested target was changed before the PM approved: the proposal becomes stale
  (FR-PLT-008).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-DIG-001**: The digest MUST run weekly (default Monday 08:00 in the PM's time zone)
  for opted-in PMs only, after a Planner sync.
- **FR-DIG-002**: It MUST list, per project: live tasks with no `implements`, `satisfies`,
  `mitigates` or `part_of` link; tasks deleted in Planner that still have links;
  prerequisites with no satisfying task; and active requirements with no implementing
  task (`db/queries/link_health.sql`).
- **FR-DIG-003**: For each unlinked task, Miles MUST suggest at most one link, with a
  confidence level, using `match_requirements` and `get_records`. Only high-confidence
  suggestions are pre-ticked.
- **FR-DIG-004**: "Propose selected links" MUST create one `LinkSuggestion` proposal with
  the ticked links, for approval as usual.
- **FR-DIG-005**: An empty digest MUST NOT be sent. No reminders are sent.
- **FR-DIG-006**: The card MUST show the share of linked tasks and last week's value.
- **FR-DIG-007**: Opt-in is asked once at install; opt-out is one tap on any digest.

## Success Criteria *(mandatory)*

- **SC-DIG-01**: At least 70% of high-confidence suggestions are correct on the fixture.
- **SC-DIG-02**: In the demo projects, the share of linked tasks stays at 90% or more.
- **SC-DIG-03**: The PM's time per digest is under 2 minutes (measured in the rehearsal).
