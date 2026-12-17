# Tasks: Change log and baseline diff

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform` and `001` applied changes.

## Phase 1: User Story 1 - What changed and why (P1)

- [ ] T601 [US1] `list_change_log` executor: query, revert pairing, scope delta, approver names (`src/miles_service/tools/list_change_log.py`) → FR-CHG-001, FR-CHG-002, FR-CHG-003, FR-CHG-004. **Data**
- [ ] T602 [US1] Instructions section: delta first, group by requirement (`agent/instructions.md`) → FR-CHG-003, FR-CHG-004. **Agent**
- [ ] T603 [P] [US1] Fixture: Phoenix with applied, rejected and reverted changes (`db/seed/`, `eval/datasets/changelog.jsonl`) → SC-CHG-01. **Test**

## Phase 2: User Story 2 - Table for a change order (P2)

- [ ] T604 [US2] Instructions for the Markdown table format (`agent/instructions.md`) → FR-CHG-005. **Agent**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-CHG-001 | T601 | EV-CHG-01, EV-ACC-03 |
| FR-CHG-002 | T601 | EV-CHG-01, EV-CHG-02 |
| FR-CHG-003 | T601, T602 | EV-CHG-03 |
| FR-CHG-004 | T601, T602 | EV-CHG-01 |
| FR-CHG-005 | T604 | EV-CHG-04 |
| SC-CHG-01 | T603 | EV-CHG-01 |
| SC-CHG-02 | T601 | EV-CHG-03 |
