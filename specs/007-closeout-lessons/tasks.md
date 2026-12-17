# Tasks: Close-out lesson drafting

**Input**: [spec.md](spec.md), [plan.md](plan.md). Post-hackathon, except T701.

## Phase 1: Now (needed by the prepared lessons set)

- [ ] T701 [P] `redaction.py` + unit tests (`src/miles_service/redaction.py`, `tests/test_redaction.py`) → FR-CLO-004. **Data**

## Phase 2: User Story 1 - Draft lessons (P1, later)

- [ ] T702 [US1] Close-out trigger and SQL input collection (`src/miles_service/closeout.py`) → FR-CLO-001, FR-CLO-002. **Data**
- [ ] T703 [US1] Instructions section for lesson drafting and duplicate checks (`agent/instructions.md`) → FR-CLO-003. **Agent**
- [ ] T704 [P] [US1] Fixture: Phoenix with occurred risks and late prerequisites (`eval/datasets/closeout.jsonl`) → SC-CLO-01. **Test**

## Phase 3: User Story 1 - PM shares lessons (P1, later)

- [ ] T705 [US1] Apply `LessonDraft`: redact again, ticked lessons → Approved with the PM as approver, unticked → Rejected; `lesson_review` card (`src/miles_service/approvals.py`) → FR-CLO-005. **Data**
- [ ] T706 [US1] Index approved lessons; exclude rejected ones (`src/miles_service/ingest.py`, `tools/find_lessons.py`) → FR-CLO-006. **Data**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-CLO-001 | T702 | EV-CLO-04 |
| FR-CLO-002 | T702 | EV-CLO-01 |
| FR-CLO-003 | T703 | EV-CLO-01 |
| FR-CLO-004 | T701 | CHK-16, EV-CLO-02 |
| FR-CLO-005 | T705 | EV-CLO-03, EV-CLO-05, CHK-04 |
| FR-CLO-006 | T706 | EV-ACC-05, EV-CLO-05 |
| SC-CLO-01 | T704 | EV-CLO-01 |
| SC-CLO-02 | T701 | CHK-16 |
