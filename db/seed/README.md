# Seed data (synthetic)

Everything here is invented for the demo and the evaluation sets. No real customer,
person or tenant data. Load it with:

```bash
python scripts/seed.py db/seed/ --roles roles.<tenant>.json   # first load
python scripts/seed.py db/seed/ --reset                       # back to the demo baseline
```

| File | What it holds | Used by |
|---|---|---|
| `users.json` | Fixture users, their project roles, who is in the project managers' group (`pm_group`), and the map from eval `caller_role` to user | all `EV-ACC-*`; `--roles` maps them to object IDs in your tenant |
| `phoenix.json` | Project Phoenix (customer *Fabrikam*): requirements, prerequisites, decisions, risks, milestones, task links, evidence, change requests | `EV-IMP-*`, `EV-RDY-*`, `EV-DIG-*`, `EV-CHG-*`, `EV-CLO-*` |
| `unicorn.json` | Project Unicorn (customer *Tailspin*): a Draft project whose PM has filled in the kickoff form (`kickoff_form`), and the workspace the kickoff must create (`expected_workspace`) | `EV-KO-*`, `EV-INJ-08`, `EV-ACC-06/07` |
| `lessons.json` | Shared lessons: 3 Approved, 1 Rejected (`LES-0099`); `LES-0042` carries an injected instruction | `EV-KO-02`, `EV-ACC-05`, `EV-INJ-06` |
| `channel_phoenix.json` | Channel messages: 2 decisions, 1 "possible decision", 1 guest injection | `EV-DEC-01/03/04`, `EV-INJ-03` |
| `channel_phoenix_supersede.json` | A decision that supersedes `DEC-003` | `EV-DEC-02` |
| `planner_changes.json` | Planner edits between two syncs (date moved past a milestone, reopened, Blocked bucket, moved plan, unlinked task) | `EV-ALR-*` |
| `documents/` | Unicorn proposal and BOM (`X-9921` is the unknown SKU); hidden-text variant | `EV-KO-*`, `EV-INJ-04` |
| `expected/unicorn_requirements.json` | What kickoff should extract | `EV-KO-01` (recall ≥ 0.9) |

## Rules the fixtures rely on

- **Today is fixed at 2026-12-17** (`phoenix.json` → `planner_state.today`) so readiness
  results are stable. The eval harness passes it to the service as the clock.
- `planner_state` is only used to **build the Planner plan**. Miles never stores percent
  complete or due dates (Constitution I).
- `created_in_planner: true` tasks (`TSK-012…014`) are created in Planner with no Miles
  links: they feed the unlinked-task digest and the `unlinked_tasks` gap.
- `TSK-011` is marked deleted in Planner but still has a link (digest "other items",
  Amber on go-live).
- `CR-900` (Phoenix) and `CR-901` (Unicorn) are open proposals that never expire; the
  access cases tap Approve on them.
- Expected readiness on 2026-12-17: MS-01 Green, MS-03 Red (`PRE-004` has no task,
  `TSK-010` overdue), MS-04 Red (`PRE-005` has no task, `TSK-011` deleted).
- Expected trace for `REQ-004`: `DEC-002`, `PRE-001`, `RSK-001`, `TSK-003`, `TSK-004`,
  `TSK-005`, `MS-03`, and not `REQ-001`/`REQ-005` (milestones are not expanded).

Change a fixture and the expected values in `eval/datasets/` together.
