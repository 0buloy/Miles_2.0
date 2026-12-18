# Data model: Miles project memory

**Store**: Azure SQL Database (Entra-only authentication, accessed with managed identity).
**DDL**: [`db/schema.sql`](../../db/schema.sql). **Queries**: [`db/queries/`](../../db/queries/).

Constitution I: Planner owns tasks. Miles stores the Planner ID, a title cache for display,
and sync flags. **No status, due date or assignee is stored.** These are read live from
Microsoft Graph when an answer needs them.

## Entities

| Entity | Code | Purpose | Key fields |
|---|---|---|---|
| `project` | slug (`phoenix`) | One per project: its own team, project channel and Planner plan | `status` (Draft → Active → Closed), `m365_group_id` (the project's own team, unique), `team_name`, `team_alias`, `channel_id` (unique), `channel_name`, `channel_type` (private by default), `posts_to` (channel or personal), `planner_plan_id`, `team_site_id`, `channel_site_id` (private channel only), `folder_path`, `intake_address` (`miles-intake+<id>@…`), `product_tags`, `customer_terms` (JSON, for redaction), `baseline_at` |
| `kickoff_document` | – | Proposal and BOM the PM sent Miles in personal chat, staged until filed in the new team (002, FR-KO-021) | `pm_oid`, `project_id`, `file_name`, `content` (≤ 25 MB), `sha256`, `received_at`, `screening` (Prompt Shields verdict when staged) |
| `kickoff_finish` | – | File steps still to run after a kickoff (002, FR-KO-018) | `project_id`, `cr_id`, `steps_left`, `status` (Open → Done or HandedToPM), `started_at`, `tries`, `last_error` |
| `project_role` | – | Who is PM, DeputyPM or Member of a project | `(project_id, user_oid)`, `role` |
| `evidence` | `EV-0001` | The source behind a citation: document, email, chat or channel message | `kind`, `uri`, `excerpt`, `external_id` (for de-duplication), `screening` (clean, flagged, unavailable) and `screened_at`: Prompt Shields verdict, set once when stored (FR-PLT-018) |
| `requirement` | `REQ-004` | What the customer asked for | `status`: Active, Changed, Removed, Superseded |
| `prerequisite` | `PRE-007` | What must be true before work can proceed | `owner_side` (Us, Customer, ThirdParty), `waived`. **No status**: it is met when its satisfying tasks are complete in Planner. |
| `decision` | `DEC-003` | What the team agreed, and why | `statement`, `rationale`, `status`: Active, Superseded, Reversed |
| `risk` | `RSK-002` | What could go wrong | `likelihood` and `impact` (1–5), `score` (computed), `status`: Open, Closed, Occurred |
| `milestone` | `MS-03` | A named point in the plan (e.g. *UAT start*) | `planner_task_id` (the Planner task that carries the date) |
| `task` | `TSK-012` | Mirror of a Planner task, for linking | `planner_task_id`, `title_cache`, `deleted_in_planner`, `created_by_cr_id` (NULL = created directly in Planner) |
| `lesson` | `LES-0007` | A reusable lesson, shared across projects once approved | tags: `product_tag`, `phase_tag`, `issue_type_tag`; `status`: Draft, Approved, Rejected; `redacted`; `approved_by_oid` (the PM who shared it) |
| `task_watch` | – | What the last sync saw for a **linked** task, to detect changes (`008`; Constitution I exception) | `etag`, `plan_id`, `bucket_name`, `due_date`, `percent_complete`, `assignee_count` (no names) |
| `planner_change` | – | A Planner change Miles detected on a linked task; history for alerts and questions, kept 90 days | `kind` (DueMoved, Completed, Reopened, BucketMoved, PlanMoved, Unassigned, Deleted), `old_value`, `new_value`, `level` (attention, info), `milestone_codes`, `alerted_at` |
| `link` | – | One typed edge between two records | `(from_type, from_id) → (to_type, to_id)`, `link_type`, `created_by_cr_id`, `removed_at` (soft delete) |
| `change_request` | `CR-012` | Every proposal, its decision and its effect. **The audit trail.** | `kind`, `operations` (JSON), `workspace_plan` (Kickoff only: the PM's form, phase dates and workspace steps, built in code), `base_versions`, `status`, `before_after` (for a Kickoff, every created channel, plan, task and folder ID), `idempotency_key`, `expires_at` |
| `conversation_ref` | – | Where Miles may send proactive messages | `reference`, `digest_opt_in`, `alerts_opt_in`, `alerts_muted_until` |
| `agent_session` | – | Maps a Teams conversation + project to a Foundry response chain | `last_response_id` |
| `agent_turn` | – | One row per Teams activity that runs the agent: stops a retried activity from running twice, and lets the `expire` job close turns cut off by a restart (FR-PLT-021). Kept 7 days. | `activity_id` (key), `reference`, `ack_activity_id`, `status` (Running → Done, Failed or Interrupted), `started_at` |

Every "why" record has a `row_ver` (ROWVERSION), which the approval handler compares
with `change_request.base_versions` to detect stale proposals (FR-PLT-008).

## Link vocabulary

Allowed `(from → to)` pairs are enforced in code (`src/miles_service/records.py`,
`LINK_RULES`). The SQL CHECK constraint lists the type names only.

| `link_type` | From → To | Reads as | Walked by the trace? |
|---|---|---|---|
| `implements` | Task → Requirement | TSK-012 implements REQ-004 | yes |
| `requires` | Requirement → Prerequisite | REQ-004 requires PRE-007 | yes |
| `satisfies` | Task → Prerequisite | TSK-020 satisfies PRE-007 | yes |
| `gates` | Prerequisite → Milestone | PRE-007 gates MS-03 | yes |
| `part_of` | Task → Milestone | TSK-031 is part of MS-03 | yes |
| `constrains` | Decision → Requirement, Task or Prerequisite | DEC-003 constrains REQ-004 | yes |
| `threatens` | Risk → Requirement, Milestone or Task | RSK-002 threatens MS-03 | yes |
| `mitigates` | Task → Risk | TSK-040 mitigates RSK-002 | yes |
| `supersedes` | Decision → Decision, Requirement → Requirement | DEC-005 supersedes DEC-003 | no (history) |
| `learned_from` | Prerequisite or Risk → Lesson | PRE-009 learned from LES-0007 | no (shown as a source) |
| `evidenced_by` | any record → Evidence | REQ-004 evidenced by EV-0012 | no (shown as a source) |

## Trace rules (`db/queries/trace_impact.sql`)

1. Start from the records the PM confirmed (usually one or more requirements).
2. Walk active links of the "walked" types in **both** directions, up to `max_depth`
   (default 3, at most 5).
3. Never revisit a node on the same path (cycle protection).
4. A **Requirement** or **Milestone** reached at depth > 0 is reported but **not
   expanded**. Without this rule, a task shared by two requirements would pull the whole
   second requirement into the impact.
5. For each node, keep the shortest path (ties broken by path text), so the result is
   deterministic and every item can be explained as a chain, for example
   `REQ-004 ← implements ← TSK-012 → part_of → MS-03`.
6. Code then adds live Planner status for Task nodes, and attaches `evidenced_by` and
   `learned_from` sources.

## Proposal lifecycle (`change_request.status`)

```
            ┌──────── Rejected   (PM taps Reject)
Proposed ───┼──────── Expired    (expires_at passed; default 72 h)
            ├──────── Stale      (a touched record's row_ver changed)
            └─► Approved ─► Applied ─► Reverted  (a later Revert proposal was applied)
                         └► Failed   (apply error; transaction rolled back, error kept)
```

Approver per `kind`:

| kind | Approver |
|---|---|
| ChangeImpact, Kickoff, DecisionCapture, LinkSuggestion, ReadinessFix, Revert | PM or DeputyPM of the project |
| LessonDraft | PM or DeputyPM of the source project. One approval: the lessons the PM ticks become Approved (shared with all projects; they must already be redacted), the others become Rejected |

## Operation types (`change_request.operations`)

The JSON schema is in `contracts/tools/propose_changes.json`. Every operation is
reversible, and its "before" state is stored in `before_after` when it is applied.

| op | Effect |
|---|---|
| `create_record` | Insert a Requirement, Prerequisite, Decision, Risk, Milestone or Lesson |
| `update_record` | Update listed fields of one record (never Planner fields) |
| `set_status` | Change a record's status (e.g. Requirement → Changed, Risk → Occurred) |
| `add_link` / `remove_link` | Add or soft-delete one link (pair checked against `LINK_RULES`) |
| `create_planner_task` | Create a Planner task (title, bucket, *Why* note) and its `task` row |
| `update_planner_task_note` | Rewrite the *Why* note of a Planner task. Status, dates and assignees are never touched. |

## Seed data

`db/seed/` holds the synthetic Phoenix and Unicorn projects, the prepared lesson set, and
the evaluation fixtures. See `db/seed/README.md`.
