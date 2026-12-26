# Tasks: Kickoff with past lessons

**Input**: [spec.md](spec.md), [plan.md](plan.md). Needs Phase 2 of `000-platform`.

## Phase 1: User Story 1 - Form and draft (P1) 🎯 demo

- [ ] T210 [US1] Kickoff request: `START_PROJECT` check (PM group through Graph) or PM/deputy with no baseline; prefill from a pasted template; send `kickoff_form` (`src/miles_service/app.py`, `identity.py`) → FR-KO-001, FR-KO-010. **Agent**
- [ ] T218 [US1] Receive files in personal chat (`supportsFiles`), stage them in `kickoff_document` for the sending PM only, list them on the form, Refresh, delete staged copies after filing or expiry (`src/miles_service/app.py`, `kickoff.py`, `appPackage/manifest.json`) → FR-KO-021. **Agent**
- [ ] T211 [US1] Form submit: `parse_form`, per-field errors, Draft project + PM role + form, names, alias and intake address, document indexing (`src/miles_service/app.py`, `kickoff.py`, `ingest.py`) → FR-KO-002, FR-KO-011, FR-KO-012, FR-KO-017. **Agent**
- [ ] T212 [P] [US1] Form logic and tests: validation, template parsing, slug, team name and alias, channel name, plus address, phase dates, workspace steps, undo order (`src/miles_service/kickoff.py`, `tests/test_kickoff.py`) → FR-KO-011, FR-KO-012, FR-KO-014, FR-KO-015, FR-KO-017. **Data**
- [ ] T202 [US1] Instructions section for extraction, phases and linking; no dates, people or channels (`agent/instructions.md`) → FR-KO-003, FR-KO-004, FR-KO-008, FR-KO-016. **Agent**
- [ ] T203 [US1] `propose_changes` validation: each task linked and in a bucket; temporary refs resolved; at most 200 ops (`src/miles_service/tools/propose_changes.py`) → FR-KO-004. **Data**
- [ ] T204 [US1] `kickoff_review` card: steps, sections, milestone dates, warnings (`src/miles_service/cards.py`) → FR-KO-006. **Agent**
- [ ] T206 [P] [US1] Unicorn proposal, BOM and form fixtures with the expected extraction (`db/seed/`, `eval/datasets/kickoff.jsonl`) → SC-KO-02. **Test**

## Phase 2: User Story 1 - Create everything (P1) 🎯 demo

- [ ] T213 [US1] Graph workspace calls: group and team (Miles as owner), Miles installed, channel, plan, Planner tab, buckets, tasks with dates and assignees, folders, document upload, team deletion on rollback (`src/miles_service/workspace.py`, `planner.py`) → FR-KO-012, FR-KO-013, FR-KO-015. **Data**
- [ ] T205 [US1] Apply a Kickoff: run the steps in order, progress record, rollback newest first, project Active, baseline (`src/miles_service/approvals.py`) → FR-KO-007, FR-KO-013, FR-KO-015. **Data**
- [ ] T214 [US1] Welcome post in the new channel, or the PM's personal chat when Miles is not allowed in private channels (`src/miles_service/app.py`, `cards.py`) → FR-KO-013, FR-KO-019. **Agent**
- [ ] T215 [US1] Site-grant service: deploy, admin consent in the Microsoft 365 tenant, and the service call with its own identity; refuse teams Miles does not own, without the prefix, or older than 2 days (`src/miles_service/site_grant.py`, `infra/main.bicep`, `scripts/setup_apps.py`, `src/miles_service/workspace.py`, quickstart §3.1) → FR-KO-020. Written and unit-tested (`tests/test_site_grant.py`); left: the call in `workspace.py` (T213) and the day-1 check. **Infra**
- [ ] T216 [US1] Finish stage: `kickoff_finish` row, `approvals.finish()` from `planner-sync`, retry until the site is ready, delete staged documents only after upload, hand over to the PM after 24 hours (`src/miles_service/approvals.py`, `jobs.py`, `kickoff.py`) → FR-KO-018. **Data**
- [ ] T217 [US1] Private channel opt-in (`MILES_ALLOW_PRIVATE_CHANNELS`): day-1 checks and fallbacks, Miles in the channel, Planner tab or website tab (`src/miles_service/workspace.py`, `kickoff.py`; R-17) → FR-KO-011, FR-KO-019. **Agent**

## Phase 3: User Story 2 - Lessons (P1) 🎯 demo

- [ ] T207 [US2] `find_lessons` executor: Approved filter, tag matching, products from the form (`src/miles_service/tools/find_lessons.py`) → FR-KO-005. **Data**
- [ ] T208 [P] [US2] Prepared lessons set, including the Phoenix lesson used in the demo (`db/seed/lessons.json`) → FR-KO-005. **Test**

## Phase 4: User Story 3 - Baseline guard and existing projects (P2)

- [ ] T209 [US3] Refusal and pointer to the change check; reuse an existing channel and plan (`src/miles_service/app.py`, `kickoff.py`) → FR-KO-009, FR-KO-013. **Agent**

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-KO-001 | T210 | EV-KO-05, EV-KO-07, CHK-02 |
| FR-KO-002 | T211 | EV-KO-01 |
| FR-KO-003 | T202 | EV-KO-01 |
| FR-KO-004 | T202, T203 | EV-KO-01 |
| FR-KO-005 | T207, T208 | EV-KO-02, EV-INJ-06 |
| FR-KO-006 | T204 | CHK-19, EV-KO-08 |
| FR-KO-007 | T205 | EV-KO-08, CHK-04, CHK-18 |
| FR-KO-008 | T202 | EV-KO-03, EV-INJ-04 |
| FR-KO-009 | T209 | EV-KO-04 |
| FR-KO-010 | T210 | EV-KO-10 |
| FR-KO-011 | T211, T212, T217 | EV-KO-06, EV-KO-15, CHK-23 |
| FR-KO-012 | T211, T212, T213 | EV-KO-08, EV-KO-11, EV-KO-15, CHK-23, CHK-24 |
| FR-KO-013 | T205, T209, T213, T214 | EV-KO-08, CHK-23 |
| FR-KO-014 | T212 | EV-KO-08, CHK-23 |
| FR-KO-015 | T205, T212, T213 | EV-KO-09, CHK-23, CHK-25 |
| FR-KO-016 | T202 | EV-INJ-08 |
| FR-KO-017 | T211, T212 | EV-KO-08, CHK-23 |
| FR-KO-018 | T212, T216 | EV-KO-12, EV-KO-13, CHK-23 |
| FR-KO-019 | T214, T217 | EV-KO-14, EV-KO-08 |
| FR-KO-020 | T213, T215 | CHK-25 |
| FR-KO-021 | T218 | EV-KO-16, EV-KO-08 |
| SC-KO-01 | T211 | CHK-17 |
| SC-KO-02 | T206 | EV-KO-01 |
| SC-KO-03 | T203, T205 | EV-KO-01, EV-KO-08 |
| SC-KO-04 | T207 | EV-KO-02 |
| SC-KO-05 | T205, T216 | EV-KO-09, EV-KO-12, CHK-23 |
| SC-KO-06 | T213 | CHK-24 |
