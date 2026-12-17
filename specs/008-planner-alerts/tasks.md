# Tasks: Planner change alerts

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs the Planner sync (T017) of `000-platform` and the readiness rules of `003`.

## Phase 1: Foundation

- [x] T800 [P] Change detection and alert rules + unit tests (`src/miles_service/change_watch.py`, `tests/test_change_watch.py`); readiness rule "task due after milestone" (`readiness.py`) → FR-ALR-002, FR-ALR-003, FR-ALR-004, FR-ALR-005. **Data**
- [ ] T801 `task_watch` / `planner_change` tables, sync step for linked tasks, single-task read for missing tasks (`db/schema.sql`, `src/miles_service/planner.py`) → FR-ALR-001, FR-ALR-006, NFR-ALR-02. **Data**

## Phase 2: User Story 1 and 2 - Alerts (P1)

- [ ] T802 [US1] Readiness before/after for affected milestones; record `planner_change` with level and milestones (`src/miles_service/planner.py`) → FR-ALR-003, FR-ALR-004. **Data**
- [ ] T803 [US1] Send step: opted-in PMs/deputies, send window, mute, batch, `change_alert` card, `alerted_at` (`src/miles_service/jobs.py`, `cards.py`) → FR-ALR-005, NFR-ALR-01. **Agent**
- [ ] T804 [US2] `checkReadiness` and `proposeUnlink` verbs (`LinkSuggestion` with `remove_link`), never a direct write (`src/miles_service/app.py`) → FR-ALR-006, FR-ALR-009. **Agent**

## Phase 3: User Story 3 - Awareness in answers (P1)

- [ ] T806 [US3] `recent_changes` in `check_readiness`, `include_planner_changes` in `list_change_log` (`db/queries/planner_changes.sql`, `tools/check_readiness.py`, `tools/list_change_log.py`) → FR-ALR-007. **Data**
- [ ] T807 [US3] Instructions: cite "Planner:" changes as history, live state as current (`agent/instructions.md`) → FR-ALR-007. **Agent**

## Phase 4: User Story 4 - Opt in, mute, stop (P2)

- [ ] T805 [US4] Welcome-card opt-in, `muteAlerts`, `alertsOptIn`, `alertsOptOut` (`src/miles_service/app.py`) → FR-ALR-008. **Agent**
- [ ] T808 [P] Retention: delete `planner_change` after 90 days and orphaned `task_watch` rows in the `expire` job (`src/miles_service/jobs.py`) → FR-ALR-010. **Data**
- [ ] T809 [P] Fixtures and cases (`db/seed/planner_changes.json`, `eval/datasets/alerts.jsonl`) → SC-ALR-01, SC-ALR-02. **Test**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-ALR-001 | T801 | CHK-21, EV-ALR-08 |
| FR-ALR-002 | T800 | CHK-21 |
| FR-ALR-003 | T800, T802 | CHK-21, EV-ALR-01, EV-ALR-02 |
| FR-ALR-004 | T800, T802 | CHK-21, EV-ALR-01, EV-ALR-03, EV-ALR-05 |
| FR-ALR-005 | T800, T803 | CHK-21, EV-ALR-03, EV-ALR-04 |
| FR-ALR-006 | T801, T804 | EV-ALR-05 |
| FR-ALR-007 | T806, T807 | EV-ALR-06, EV-ALR-07 |
| FR-ALR-008 | T805 | EV-ALR-09, CHK-11 |
| FR-ALR-009 | T804 | EV-ALR-05, CHK-04 |
| FR-ALR-010 | T808 | CHK-20 |
| NFR-ALR-01 | T803 | CHK-22 |
| NFR-ALR-02 | T801 | CHK-22 |
| SC-ALR-01 | T809 | EV-ALR-01, EV-ALR-03 |
| SC-ALR-02 | T800, T809 | CHK-21, EV-ALR-04 |
| SC-ALR-03 | T803 | CHK-22 |
