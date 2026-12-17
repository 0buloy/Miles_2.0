# Feature Specification: Planner change alerts

**Feature ID**: 008-planner-alerts
**Created**: 2026-12-17
**Status**: Draft · **Demo priority**: Should (added after review)
**Input**: User request: "whenever a task is updated or moved in Planner, the agent must also be aware". Constitution 1.2.0 (principles I and VI).
**Depends on**: [000-platform](../000-platform/spec.md) (Planner sync), [003-milestone-readiness](../003-milestone-readiness/spec.md) (readiness rules)

People change Planner all day: they move due dates, drag tasks between buckets, complete
or reopen them, move them to another plan, or delete them. Until now Miles only saw the
state of a task when someone asked a question. With this feature, the Planner sync
(every 15 minutes) notices changes to **linked** tasks, works out in code what each change
does to the milestones and prerequisites, and:

- tells the PM **only** when something needs attention (for example, a moved date turns
  *UAT start* Red), in one card per project, in working hours;
- keeps a short history, so Miles can answer "what changed in Planner this week?" and
  mention recent changes in readiness and impact answers.

Miles never changes Planner because of a change it detected. Any fix is a proposal the PM
approves (Constitution II).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Warned when a Planner change puts a milestone at risk (Priority: P1)

**Why this priority**: This is the point of the feature. PMs find out about a slipped
date at the next status meeting; Miles can tell them within 20 minutes, with the reason.

**Independent Test**: EV-ALR-01 … EV-ALR-03 on the Phoenix fixture.

**PM steps**: 1 (read the card; tap "Check readiness" for the full picture and its
"Draft fixes" option from `003`).

**Acceptance Scenarios**:
1. **Given** TSK-002 (part of MS-02 *Pilot wave 1*, due 12 Jan) is due 8 Jan, **When**
   someone moves its due date to 15 Jan in Planner, **Then** within 20 minutes in
   working hours the PM gets one card: "MS-02 Pilot wave 1: Green → Red. TSK-002 is due
   after the milestone", with a "Check readiness" button.
2. **Given** a task that satisfies a gating prerequisite is reopened, **When** that turns
   the milestone Amber or Red, **Then** the PM is alerted; if the milestone status does
   not change, the reopening is listed only under "Also changed" on the next card that
   is sent anyway.
3. **Given** the late task's date is moved back before the milestone, **Then** the PM
   gets "MS-02 is back to Green".
4. **Given** a change only moves a task to another ordinary bucket or completes it
   without changing any milestone status, **Then** no card is sent.

---

### User Story 2 - Miles follows tasks that are moved or deleted (Priority: P1)

**PM steps**: 2. (1) Tap "Propose removing its links" (only if the PM wants that).
(2) Approve the proposal.

**Acceptance Scenarios**:
1. **Given** a linked task is moved to another plan, **When** the sync runs, **Then**
   Miles keeps its links, records the new plan, and alerts the PM: "TSK-006 was moved to
   *Phoenix Phase 2*. Its links are kept." The task is not reported as deleted.
2. **Given** a linked task is deleted in Planner, **Then** the PM is alerted with the
   records it was linked to, and the task is flagged as deleted (as in `003` and `005`).
3. **Given** the PM taps "Propose removing its links", **Then** a `LinkSuggestion`
   proposal with `remove_link` operations is created and needs Approve as usual.
4. **Given** the last person assigned to a task on a milestone path is removed, or the
   task is moved into the *Blocked* bucket, **Then** the PM is alerted.

---

### User Story 3 - Miles knows recent changes when asked (Priority: P1)

**PM steps**: 1 (ask).

**Acceptance Scenarios**:
1. **Given** TSK-002's date moved yesterday, **When** anyone on the project asks "Are we
   ready for the pilot wave 1?", **Then** the answer gives the live status and says
   "Planner: TSK-002 due date moved from 8 Jan to 15 Jan (yesterday)".
2. **Given** several changes this week, **When** the PM asks "What changed in Planner
   this week?", **Then** Miles lists the detected changes on linked tasks with what each
   affected (milestones, prerequisites), newest first.
3. **Given** a task that is not linked to anything, **Then** its changes are not tracked;
   the answer's gaps say that unlinked tasks are not watched.

---

### User Story 4 - Opt in, mute or stop (Priority: P2)

**PM steps**: 1 (one tap).

**Acceptance Scenarios**:
1. **Given** the app is installed for a PM, **Then** the welcome card asks once whether
   to turn on change alerts (default suggestion: on), next to the weekly link check.
2. **Given** the PM taps "Mute for 7 days" or "Stop change alerts", **Then** no alert
   cards are sent for that project for 7 days, or until the PM turns them on again.
   Changes are still recorded, so questions (US3) still see them.

### Edge Cases

- Many changes at once (a whole plan re-dated): one card, at most 10 items, "and N more".
- A change outside working hours or at the weekend: held and merged into the first card
  of the next working window.
- The same change seen again (a sync retried): never alerted twice.
- A task changed back and forth between two syncs: only the net difference is seen; if
  the etag changed but nothing tracked did, nothing is recorded.
- Planner unavailable during a sync: no events, no alert; the next sync catches up.
- First sync after a task gets its first link: that sync is its baseline, so no event.
- A milestone's own Planner task (the one carrying its date) moves: treated like any
  other change; readiness before and after uses the old and new milestone date.
- The Member, not the PM, made the change: the alert still goes only to opted-in PMs and
  deputies; members get no alerts.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-ALR-001**: Each Planner sync MUST record, for linked tasks only (any link, plus
  milestone date tasks), the watch state: etag, plan, bucket, due date, percent complete
  and number of assignees. Assignee names MUST NOT be stored.
- **FR-ALR-002**: Code (`src/miles_service/change_watch.py`) MUST turn differences into
  events: DueMoved, Completed, Reopened, BucketMoved, PlanMoved, Unassigned, Deleted. An
  unchanged etag means no event, and a first sighting is a baseline.
- **FR-ALR-003**: For every milestone reached from a changed task (part of it, satisfies
  a prerequisite that gates it, or carries its date), code MUST compute readiness before
  and after the change with the `003` rules, including the rule "an unfinished task is
  due after the milestone".
- **FR-ALR-004**: An event MUST be marked *attention* when: a milestone's status gets
  worse; a milestone recovers to Green; a linked task is deleted or moved to another
  plan; a task on a milestone path loses all its assignees; or a task is moved into an
  alert bucket (setting, default *Blocked*). All other events are *info*.
- **FR-ALR-005**: Alerts MUST go to opted-in PMs and deputies of the project only, as at
  most one card per project per sync, only Monday–Friday 08:00–18:00 in the PM's time
  zone (held and merged otherwise), with at most 10 items plus "and N more". A card is
  sent only if it has at least one attention item, and no event is alerted twice.
- **FR-ALR-006**: A linked task missing from its plan MUST be read individually; if it is
  in another plan, Miles keeps its links and records the move instead of flagging it as
  deleted.
- **FR-ALR-007**: `check_readiness` MUST return the changes of the last 7 days on the
  milestone's path (`recent_changes`), and `list_change_log` MUST return detected Planner
  changes when `include_planner_changes` is true. Answers MUST cite them as Planner
  changes with dates and keep the live state as the current state.
- **FR-ALR-008**: Opt-in MUST be asked once at install; mute (7 days) and stop MUST each
  be one tap on any alert card. Muted or not, changes are still recorded.
- **FR-ALR-009**: Miles MUST NOT change Planner or any record because of a detected
  change. Fixes go through `ReadinessFix` or `LinkSuggestion` proposals.
- **FR-ALR-010**: `planner_change` rows MUST be deleted after 90 days (setting), and the
  watch state of a task MUST be deleted when it has no links left.

### Non-functional Requirements

- **NFR-ALR-01**: In working hours, a relevant change reaches the PM within 20 minutes
  (15-minute sync plus processing).
- **NFR-ALR-02**: A sync of a 200-task plan uses one list call per plan plus one call per
  missing linked task, and finishes within 60 seconds without Graph throttling errors.

## Success Criteria *(mandatory)*

- **SC-ALR-01**: On the fixture, 100% of attention changes produce an alert, and a sync
  with info changes only sends no card.
- **SC-ALR-02**: Across repeated syncs of the same state, 0 duplicate alerts.
- **SC-ALR-03**: In the rehearsal week, at most 3 alert cards per project per working day.
