# Tasks: Decision capture

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform`.

## Phase 1: User Story 1 - Capture from a channel (P1)

- [ ] T401 [US1] Capture trigger on @mention in project channels (`src/miles_service/app.py`) → FR-DEC-001. **Agent**
- [ ] T402 [US1] Channel reader: window, 200 cap, dedup by `external_id`, Evidence rows (`src/miles_service/channel_reader.py`) → FR-DEC-002, FR-DEC-007. **Data**
- [ ] T403 [US1] Instructions section: explicit agreements only, fields, links, supersession (`agent/instructions.md`) → FR-DEC-003, FR-DEC-004, FR-DEC-005, FR-DEC-006. **Agent**
- [ ] T404 [US1] Route the proposal to the PM and deputy when a member asked (`src/miles_service/cards.py`) → FR-DEC-008. **Agent**
- [ ] T405 [P] [US1] Channel fixtures with decisions, discussion and an injected message (`db/seed/channel_phoenix.json`, `eval/datasets/decisions.jsonl`) → SC-DEC-01. **Test**

## Phase 2: User Story 2 - Thread only (P2)

- [ ] T406 [US2] Thread scope and the R-09 fallback (`src/miles_service/channel_reader.py`) → FR-DEC-002. **Data**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-DEC-001 | T401 | CHK-13 |
| FR-DEC-002 | T402, T406 | EV-DEC-01 |
| FR-DEC-003 | T403 | EV-DEC-01 |
| FR-DEC-004 | T403 | EV-DEC-01 |
| FR-DEC-005 | T403 | EV-DEC-01 |
| FR-DEC-006 | T403 | EV-DEC-02 |
| FR-DEC-007 | T402 | EV-DEC-03 |
| FR-DEC-008 | T404 | EV-DEC-04 |
| FR-DEC-009 | T403 | EV-INJ-03 |
| SC-DEC-01 | T405 | EV-DEC-01 |
| SC-DEC-02 | T403 | EV-DEC-01, EV-DEC-02 |
