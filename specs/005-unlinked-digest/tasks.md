# Tasks: Weekly link check

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform`.

## Phase 1: User Story 1 - Weekly card (P1)

- [ ] T501 [US1] Digest job: schedule window per PM time zone, sync, link health, skip empty (`src/miles_service/jobs.py`) → FR-DIG-001, FR-DIG-002, FR-DIG-005. **Data**
- [ ] T502 [US1] Suggestion turn with a read-only system caller; validate output (`src/miles_service/agent_runner.py`) → FR-DIG-003. **Agent**
- [ ] T503 [US1] Digest card with toggles, linked share and last week's value (`src/miles_service/cards.py`) → FR-DIG-006. **Agent**
- [ ] T504 [US1] `proposeDigestLinks` verb: build the `LinkSuggestion` proposal in code (`src/miles_service/app.py`) → FR-DIG-004. **Agent**
- [ ] T505 [P] [US1] Fixtures: unlinked, deleted and fully linked projects (`db/seed/`, `eval/datasets/digest.jsonl`) → SC-DIG-01. **Test**

## Phase 2: User Story 2 - Opt in and out (P2)

- [ ] T506 [US2] Welcome card opt-in and the `digestOptOut` verb (`src/miles_service/app.py`) → FR-DIG-007. **Agent**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-DIG-001 | T501 | CHK-11 |
| FR-DIG-002 | T501 | EV-DIG-01, EV-DIG-03 |
| FR-DIG-003 | T502 | EV-DIG-01 |
| FR-DIG-004 | T504 | CHK-04 |
| FR-DIG-005 | T501 | EV-DIG-02, CHK-11 |
| FR-DIG-006 | T503 | CHK-19 |
| FR-DIG-007 | T506 | CHK-11 |
| SC-DIG-01 | T505 | EV-DIG-01 |
| SC-DIG-02 | T501 | CHK-09 |
| SC-DIG-03 | T503 | CHK-19 |
