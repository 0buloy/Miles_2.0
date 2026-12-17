# Tasks: Milestone readiness

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform`.

## Phase 1: User Story 1 - Ask if ready (P1) 🎯 demo

- [ ] T301 [US1] `readiness.py`: the rules in FR-RDY-003, with settings (`src/miles_service/readiness.py`) → FR-RDY-003. **Data**
- [ ] T302 [P] [US1] Unit tests for every rule boundary (`tests/test_readiness.py`) → CHK-15. **Data**
- [ ] T303 [US1] `check_readiness` executor: milestone resolution, SQL, live Planner merge, gaps (`src/miles_service/tools/check_readiness.py`) → FR-RDY-001, FR-RDY-002. **Data**
- [ ] T304 [US1] Instructions section: status first, at most 5 reasons, next steps as text (`agent/instructions.md`) → FR-RDY-004, FR-RDY-007. **Agent**
- [ ] T305 [P] [US1] Fixtures: Phoenix UAT (Red), Unicorn design sign-off (Green), an ambiguous name (`db/seed/`, `eval/datasets/readiness.jsonl`) → SC-RDY-01. **Test**

## Phase 2: User Story 2 - Draft fixes (P2)

- [ ] T306 [US2] "Draft fixes" action for PM/deputy and the `ReadinessFix` turn (`src/miles_service/app.py`, `cards.py`) → FR-RDY-005. **Agent**

## Phase 3: User Story 3 - Heads-up (P3)

- [ ] T307 [US3] Heads-up in the daily job, opt-in only, one per milestone (`src/miles_service/jobs.py`) → FR-RDY-006. **Agent**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-RDY-001 | T303 | EV-RDY-01, EV-RDY-03 |
| FR-RDY-002 | T303 | EV-RDY-01, EV-RDY-02 |
| FR-RDY-003 | T301, T302 | CHK-15, EV-RDY-01, EV-RDY-02, EV-RDY-04 |
| FR-RDY-004 | T304 | EV-RDY-01 |
| FR-RDY-005 | T306 | EV-RDY-04 |
| FR-RDY-006 | T307 | CHK-11 |
| FR-RDY-007 | T304 | EV-RDY-05 |
| SC-RDY-01 | T305 | EV-RDY-01, EV-RDY-02, EV-RDY-04 |
| SC-RDY-02 | T303 | CHK-17 |
| SC-RDY-03 | T304 | EV-RDY-01, EV-RDY-04 |
