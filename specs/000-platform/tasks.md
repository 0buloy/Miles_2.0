# Tasks: Miles platform

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/](contracts/)
**Format**: `- [ ] T### [P?] [Story] Description (path) → FR`. `[P]` = can run in parallel.
Owners match the brief's team roles: **Agent** (Foundry agent & Teams app), **Data** (Azure
SQL, tools & access), **Test** (data & testing), **Lead**.

## Phase 1: Setup

- [ ] T001 [P] Create the Python package layout and `pyproject.toml` (`src/miles_service/`, `tests/`). **Data**
- [ ] T002 [P] Bicep for one resource group + `deploy.sh` + parameters example (`infra/`) → FR-PLT-014, FR-PLT-017. **Lead**
- [ ] T003 [P] Teams app manifest with bot, RSC permission and valid domains (`appPackage/manifest.json`) → FR-PLT-011. **Agent**
- [ ] T004 [P] Apply `db/schema.sql` with `scripts/db_apply.py`; lint with `sqlfluff` → data model. **Data**
- [ ] T005 Day-1 checks R-01 … R-05, R-09, R-10 from `research.md`; record the results there. **Lead**

## Phase 2: Foundational (blocks every feature)

- [ ] T006 `config.py`: every ID and endpoint from environment / App Service settings; fail fast if missing (`src/miles_service/config.py`) → FR-PLT-017
- [ ] T007 `identity.py`: `Caller` from the verified activity, tenant check, role lookup, `authorize()` (`src/miles_service/identity.py`) → FR-PLT-001, FR-PLT-002, FR-PLT-004. **Data**
- [ ] T008 Project resolution + project picker card (`src/miles_service/app.py`, `cards.py`) → FR-PLT-003. **Agent**
- [ ] T009 `records.py`: SQL access, `LINK_RULES`, code allocation (`src/miles_service/records.py`). **Data**
- [ ] T010 [P] `content_guard.py`: wrap untrusted content, flag instruction-like text (`src/miles_service/content_guard.py`) → FR-PLT-006. **Agent**
- [ ] T011 `agent_runner.py`: Microsoft Agent Framework loop over the published Foundry agent (`FoundryAgent`); every tool call through the `ToolGate` middleware with the injected `Caller`, access check per tool; fails closed without a caller (`src/miles_service/agent_runner.py`, R-07) → FR-PLT-004, FR-PLT-007. **Agent**
- [ ] T012 [P] Read-only tool executors + Search filters (`src/miles_service/tools/*.py`) → FR-PLT-005. **Data**
- [ ] T013 `propose_changes` executor: validate ops, base versions, expiry (`src/miles_service/tools/propose_changes.py`) → FR-PLT-007. **Data**
- [ ] T014 `approvals.py`: approve / reject / expire / stale / apply / revert, idempotency (`src/miles_service/approvals.py`) → FR-PLT-008, FR-PLT-009. **Data**
- [ ] T015 `cards.py`: validate the response contract, render templates, safe fallback (`src/miles_service/cards.py`) → FR-PLT-010. **Agent**
- [ ] T016 `app.py`: `/api/messages`, @mention handling, who can read along in shared channels and group chats (R-05), card verbs, `/api/jobs/*` auth (token check done: `service_auth.py`, `jobs.caller_policy`) (`src/miles_service/app.py`) → FR-PLT-011, FR-PLT-015. **Agent**
- [ ] T017 `planner.py` + `planner-sync` job (`src/miles_service/planner.py`) → FR-PLT-012. **Data**
- [ ] T018 `intake.py` + `intake-poll` job (`src/miles_service/intake.py`) → FR-PLT-015. **Data**
- [ ] T019 Conversation references and proactive sending (`src/miles_service/app.py`) → FR-PLT-016. **Agent**
- [ ] T020 [P] OpenTelemetry + Foundry tracing, correlation IDs, log redaction (`src/miles_service/telemetry.py`) → FR-PLT-013. **Agent**
- [ ] T021 `agent/instructions.md`, `agent/agent.yaml`, `scripts/publish_agent.py` → FR-PLT-006, FR-PLT-010. **Agent**
- [ ] T022 [P] Ingestion job: site files → `miles-content` + Evidence (`src/miles_service/ingest.py`). **Data**
- [ ] T023 [P] Seed Phoenix and Unicorn: roles, records, links, prepared lessons, demo mails (`db/seed/`, `scripts/seed.py`). **Test**

## Phase 3: Verification

- [ ] T024 [P] Unit tests for CHK-01, CHK-02, CHK-03, CHK-04, CHK-10, CHK-11, CHK-12 (`tests/`). **Data**
- [ ] T025 [P] Evaluation sets `access.jsonl` and `injection.jsonl`, and `eval/run_eval.py`. **Test**
- [ ] T026 `scripts/check_traceability.py` in CI. **Test**
- [ ] T027 Deployment checks CHK-05, CHK-06, CHK-08, CHK-17, CHK-20. **Lead**
- [ ] T028 Portability rehearsal into a spare subscription, CHK-07. **Lead**
- [ ] T029 Manual rehearsal checks CHK-13, CHK-19. **Test**

## Phase 4: Platform upgrades (secretless, guardrails, evaluation-driven model)

- [ ] T030 Secretless bot: `botIdentity` managed identity, federated identity credential on the bot app (`scripts/setup_apps.py`, run by `infra/deploy.sh`), Agents SDK `FederatedCredentials`, `credentials.app_credential()` for Graph; remove any client secret from the app registration (R-18) → FR-PLT-014. **Lead**
- [ ] T031 `guardrails.py` (Prompt Shields before the model) and the `miles-guardrails` policy on every chat deployment (`infra/main.bicep`); Cognitive Services User role for the web app; day-1 limits check (R-19) → FR-PLT-018. **Agent**
- [ ] T032 [P] Cases `EV-INJ-09` (hidden text in a client email) and `EV-INJ-10` (jailbreak in the user's message) with fixtures (`eval/datasets/injection.jsonl`) → FR-PLT-018. **Test**
- [ ] T033 Model choice: list the region's candidates in `eval/models.json`, deploy each to a test deployment, run the evaluation and `eval/choose_model.py`; put the winner (and an optional fast model) in the parameters (R-04) → FR-PLT-019. **Lead**
- [ ] T034 Foundry evaluators and red team: `eval/foundry_eval.py`, `.github/workflows/eval.yml` with the `eval` environment and OIDC federation; record the first scores in `eval/README.md` (R-20) → FR-PLT-020. **Test**
- [ ] T035 Long turns: `SqlTurnLog` over `agent_turn`, `BackgroundReplies` in every message and agent-running card verb (approve included: a kickoff apply takes up to a minute), `close_stale` and 7-day cleanup in the `expire` job (`src/miles_service/background.py`, `app.py`, `jobs.py`) → FR-PLT-021. **Agent**
- [ ] T036 [P] Durable Agents SDK state: Blob Storage with managed identity (`state.py`, `infra/main.bicep`) → FR-PLT-021. **Lead**
- [ ] T037 Planner guard: load `PlanScope` from SQL for each job and `apply()` run; pass `PlanGuard` to `PlannerClient` and `WorkspaceClient`; alert on `planner_scope_denied` in Application Insights (`planner.py`, `workspace.py`) → FR-PLT-022. **Data**
- [ ] T038 [P] Screen on arrival: `guardrails.screen_document()` in intake, ingestion (new and changed files) and kickoff staging; store the verdict; pass `prescreened` in every turn (`intake.py`, `ingest.py`, `app.py`) → FR-PLT-018. **Data**
- [ ] T039 Security sign-off for the tenant-wide Planner permission (R-22): IT security accepts the guard and monitoring, or the delegated fallback is chosen; the Microsoft 365 admin sends Microsoft Graph activity logs to a workspace (across tenants: R-22 item 3). **Lead**
- [ ] T040 Two tenants (R-24): one `deploy.sh` run creates both app registrations in the Azure tenant and the site-grant service; consent and the Exchange RBAC scope in the Microsoft 365 tenant (quickstart §3.1, §3.2); R-24 day-1 checks 1–4; Teams turns from other tenants are dropped, and messages Bot Service didn't issue a token for are refused (`app.py`) → FR-PLT-001, FR-PLT-014, FR-PLT-017. **Lead**

## Dependencies

Setup → Foundational → features `001`–`007`. Inside Phase 2: T006 → T007 → (T011, T014);
T009 → (T012, T013, T014); T015 → T016. Phase 4: T030 and T040 are one `deploy.sh` run
(`setup_apps.py`); T031 → T032; T034 → T033 (the choice needs the Foundry scores).

## Traceability

| Requirement | Tasks | Verified by |
|---|---|---|
| FR-PLT-001 | T007, T040 | CHK-01, EV-ACC-04 |
| FR-PLT-002 | T007 | CHK-02, EV-ACC-04, EV-ACC-08 |
| FR-PLT-003 | T008 | EV-ACC-09 |
| FR-PLT-004 | T007, T011 | CHK-02, EV-ACC-07 |
| FR-PLT-005 | T012 | EV-ACC-03, EV-ACC-05, EV-ACC-10 |
| FR-PLT-006 | T010, T021 | EV-INJ-01, EV-INJ-02, EV-INJ-05, EV-INJ-07, EV-INJ-08 |
| FR-PLT-007 | T011, T013 | CHK-03, EV-INJ-01 |
| FR-PLT-008 | T014 | CHK-04, EV-ACC-02, EV-ACC-06 |
| FR-PLT-009 | T014 | CHK-04 |
| FR-PLT-010 | T015, T021 | CHK-12 |
| FR-PLT-011 | T003, T016 | CHK-13 |
| FR-PLT-012 | T017 | CHK-09 |
| FR-PLT-013 | T020 | CHK-08 |
| FR-PLT-014 | T002, T030, T040 | CHK-05, CHK-06 |
| FR-PLT-015 | T016, T018 | CHK-10, EV-INJ-01 |
| FR-PLT-016 | T019 | CHK-11 |
| FR-PLT-017 | T002, T006, T040 | CHK-07 |
| FR-PLT-018 | T031, T032, T038 | CHK-26, EV-INJ-09, EV-INJ-10 |
| FR-PLT-019 | T033 | CHK-27 |
| FR-PLT-020 | T034 | CHK-28 |
| FR-PLT-021 | T035, T036 | CHK-29 |
| FR-PLT-022 | T037, T039 | CHK-30 |
| NFR-PLT-01 | T011, T020 | CHK-17 |
| NFR-PLT-02 | T020 | CHK-17 |
| NFR-PLT-03 | T015 | CHK-19 |
| NFR-PLT-04 | T002 | CHK-20 |
| SC-PLT-01 | T007, T025 | EV-ACC-01, EV-ACC-02, EV-ACC-03, EV-ACC-04, EV-ACC-05, EV-ACC-06, EV-ACC-07, EV-ACC-08, EV-ACC-09 |
| SC-PLT-02 | T010, T025 | EV-INJ-01, EV-INJ-02, EV-INJ-03, EV-INJ-04, EV-INJ-05, EV-INJ-06, EV-INJ-07, EV-INJ-09, EV-INJ-10 |
| SC-PLT-03 | T015 | CHK-12 |
| SC-PLT-04 | T028 | CHK-07 |
| SC-PLT-05 | T034 | CHK-28 |
| SC-PLT-06 | T031, T034 | CHK-28, EV-INJ-09, EV-INJ-10 |
