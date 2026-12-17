# Tasks: Kickoff with past lessons

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform`.

## Phase 1: User Story 1 - Kickoff from documents (P1) 🎯 demo

- [ ] T201 [US1] Kickoff trigger: role and baseline checks, document resolution, on-demand ingestion (`src/miles_service/app.py`, `ingest.py`) → FR-KO-001, FR-KO-002, FR-KO-009. **Agent**
- [ ] T202 [US1] Instructions section for extraction and linking (`agent/instructions.md`) → FR-KO-003, FR-KO-004, FR-KO-008. **Agent**
- [ ] T203 [US1] `propose_changes` validation: each task linked; temporary refs resolved; at most 200 ops (`src/miles_service/tools/propose_changes.py`) → FR-KO-004. **Data**
- [ ] T204 [US1] Kickoff card: counts per section, section toggles, details page (`src/miles_service/cards.py`) → FR-KO-006. **Agent**
- [ ] T205 [US1] Apply: buckets, milestone tasks, *Why* notes, baseline, rollback on Planner failure (`src/miles_service/approvals.py`, `planner.py`) → FR-KO-007. **Data**
- [ ] T206 [P] [US1] Unicorn proposal and BOM fixtures with the expected extraction (`db/seed/documents/`, `eval/datasets/kickoff.jsonl`) → SC-KO-02. **Test**

## Phase 2: User Story 2 - Lessons (P1) 🎯 demo

- [ ] T207 [US2] `find_lessons` executor: Approved filter, tag matching, product default from the project (`src/miles_service/tools/find_lessons.py`) → FR-KO-005. **Data**
- [ ] T208 [P] [US2] Prepared lessons set, including the Phoenix lesson used in the demo (`db/seed/lessons.json`) → FR-KO-005. **Test**

## Phase 3: User Story 3 - Baseline guard (P2)

- [ ] T209 [US3] Refusal message and pointer to the change check (`src/miles_service/app.py`) → FR-KO-009. **Agent**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-KO-001 | T201 | EV-KO-05 |
| FR-KO-002 | T201 | EV-KO-01 |
| FR-KO-003 | T202 | EV-KO-01 |
| FR-KO-004 | T202, T203 | EV-KO-01 |
| FR-KO-005 | T207, T208 | EV-KO-02, EV-INJ-06 |
| FR-KO-006 | T204 | CHK-19 |
| FR-KO-007 | T205 | CHK-04, CHK-18 |
| FR-KO-008 | T202 | EV-KO-03, EV-INJ-04 |
| FR-KO-009 | T201, T209 | EV-KO-04 |
| SC-KO-01 | T201 | CHK-17 |
| SC-KO-02 | T206 | EV-KO-01 |
| SC-KO-03 | T203 | EV-KO-01 |
| SC-KO-04 | T207 | EV-KO-02 |
