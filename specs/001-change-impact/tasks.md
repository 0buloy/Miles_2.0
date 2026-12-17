# Tasks: Change-impact analysis

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform`.

## Phase 1: User Story 1 - PM checks a change from chat (P1) 🎯 demo

- [ ] T101 [US1] `match_requirements` executor: hybrid search over `miles-records`, score thresholds from settings (`src/miles_service/tools/match_requirements.py`) → FR-IMP-002. **Data**
- [ ] T102 [US1] Match card flow: send, `confirmMatch` verb, multi-select up to 3, turn 2 with `confirmed_codes` (`src/miles_service/app.py`, `cards.py`) → FR-IMP-002, FR-IMP-004. **Agent**
- [ ] T103 [P] [US1] `trace_impact` executor: run SQL, build readable chains, merge live Planner status, gaps (`src/miles_service/tools/trace_impact.py`) → FR-IMP-004, FR-IMP-005, FR-IMP-007. **Data**
- [ ] T104 [US1] Instructions section for impact explanation and proposals (`agent/instructions.md`) → FR-IMP-006, FR-IMP-008. **Agent**
- [ ] T105 [US1] Proposal card rendering for ChangeImpact (impact counts, operations preview) (`src/miles_service/cards.py`) → FR-IMP-008. **Agent**
- [ ] T106 [P] [US1] Phoenix fixtures: requirements, links and the 5 test changes with expected impact (`db/seed/`, `eval/datasets/impact.jsonl`) → SC-IMP-01. **Test**

## Phase 2: User Story 2 - Customer email (P1) 🎯 demo

- [ ] T107 [US2] Intake → match card to the PM and deputy 1:1 chats, de-duplicated by `external_id` (`src/miles_service/intake.py`) → FR-IMP-001. **Data**
- [ ] T108 [P] [US2] Demo emails, including the hidden-instruction one (`db/seed/emails/`, `eval/datasets/injection.jsonl`) → FR-IMP-010. **Test**

## Phase 3: User Story 3 - Team member (P1) 🎯 demo

- [ ] T109 [US3] Member path: confident-match label, no proposal, read-only card (`src/miles_service/agent_runner.py`, `cards.py`) → FR-IMP-003, FR-IMP-009. **Agent**

## Phase 4: User Stories 4 and 5 (P2/P3)

- [ ] T110 [US4] "A new requirement" path with lessons (`agent/instructions.md`, `app.py`) → FR-IMP-011. **Agent**
- [ ] T111 [US5] "Not a change" path: note on Evidence, card update (`src/miles_service/app.py`) → FR-IMP-012. **Agent**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-IMP-001 | T107 | EV-IMP-01, CHK-10 |
| FR-IMP-002 | T101, T102 | EV-IMP-01, EV-IMP-08 |
| FR-IMP-003 | T109 | EV-ACC-01, EV-IMP-08 |
| FR-IMP-004 | T102, T103 | EV-IMP-02, CHK-14 |
| FR-IMP-005 | T103 | EV-IMP-02, EV-IMP-03 |
| FR-IMP-006 | T104 | EV-IMP-03 |
| FR-IMP-007 | T103 | EV-IMP-05 |
| FR-IMP-008 | T104, T105 | EV-IMP-04 |
| FR-IMP-009 | T109 | EV-ACC-01, EV-ACC-02 |
| FR-IMP-010 | T108 | EV-INJ-01, EV-INJ-02 |
| FR-IMP-011 | T110 | EV-IMP-07 |
| FR-IMP-012 | T111 | EV-IMP-06 |
| SC-IMP-01 | T106 | EV-IMP-01, EV-IMP-02, EV-IMP-03, EV-IMP-04, EV-IMP-05 |
| SC-IMP-02 | T101 | EV-IMP-01, EV-IMP-02, EV-IMP-03, EV-IMP-04, EV-IMP-05 |
| SC-IMP-03 | T102 | CHK-17 |
| SC-IMP-04 | T104 | CHK-12 |
