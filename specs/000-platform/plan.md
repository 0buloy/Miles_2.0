# Implementation Plan: Miles platform

**Feature ID**: 000-platform | **Spec**: [spec.md](spec.md) | **Data model**: [data-model.md](data-model.md)

## Summary

One Python service (the **Miles service**) sits between Teams and a **Foundry prompt
agent**. Teams sends an activity, and the service resolves who is asking and which
project it is about. It screens untrusted content with Prompt Shields, then runs the
Foundry agent with the **Microsoft Agent Framework**, which executes the agent's
**function tools** in the service through one gate that injects the caller's identity.
It then renders the structured answer as an Adaptive Card. Writes happen only in
`approvals.apply()`, after an authorised tap. The service holds no secret: the bot signs
in with a federated credential that trusts its managed identity.

## Technical Context

| Item | Choice |
|---|---|
| Language | Python 3.12 |
| Agent | Microsoft Foundry Agent Service, **prompt agent** (`azure-ai-projects` 2.x, `PromptAgentDefinition` + `FunctionTool`), published by `scripts/publish_agent.py` |
| Agent loop | **Microsoft Agent Framework** (`agent-framework-foundry`, `FoundryAgent`): calls the published agent over the Responses API, runs the tool loop, retries, emits OpenTelemetry spans. Every tool call passes the `ToolGate` function middleware (R-07). |
| Model | One chat model deployment with function calling and structured output, an optional cheaper deployment for scheduled job turns, and one embedding deployment. **Chosen by evaluation scores**, not by name (`eval/choose_model.py`, R-04, FR-PLT-019). Names come from parameters. |
| Guardrails | Foundry guardrail policy `miles-guardrails` on every chat deployment (jailbreak, indirect attack, harm filters; blocking), and Prompt Shields called by the service before the model (`guardrails.py`, R-19, FR-PLT-018) |
| Teams | Microsoft 365 Agents SDK for Python (`microsoft-agents-hosting-aiohttp`), registered in Azure Bot Service (bot type *Single Tenant*; its app is multi-tenant when Azure and Microsoft 365 are separate tenants, R-24) |
| Data | Azure SQL Database (`mssql-python`, Entra authentication with managed identity) |
| Search | Azure AI Search (`azure-search-documents`): indexes `miles-content`, `miles-records`, `miles-lessons`. Content is pushed by a job, so no preview indexers are needed. |
| Microsoft 365 | Microsoft Graph over HTTP (`graph.py`; the `msgraph-sdk` library would double every upload) with the app identity, for Planner, SharePoint (selected sites) and the intake mailbox |
| Scheduling | Logic App (Consumption): recurrence triggers that call `/api/jobs/*` with its managed identity, whose token the service checks (`service_auth.py`). It holds no mailbox connection and no logic. |
| Tenants | Azure (resources, managed identities, Miles's two app registrations) and Microsoft 365 (Teams, Planner, Exchange, SharePoint, people) are **separate tenants**; `m365TenantId` names the second. The apps are multi-tenant and consented there; nothing needs a secret (R-24). |
| Hosting | Azure App Service (Linux) with a system-assigned managed identity. Long turns finish in the background (`background.py`); the Agents SDK keeps its state in Blob Storage (`state.py`), so restarts and a second instance lose nothing (FR-PLT-021). |
| Secrets / logs | **No secrets.** The bot app registration trusts the `bot-id` managed identity through a federated identity credential (Teams and Graph, R-18), and the site-grant service's app trusts its own; `scripts/setup_apps.py` sets both up. Everything else uses the web app's managed identity. Application Insights + Foundry tracing via OpenTelemetry. |
| Testing | `pytest` for code; `eval/run_eval.py` for our cases; Foundry's agent evaluators and AI red teaming (`eval/foundry_eval.py`, R-20) in the `eval` workflow |

### Constraints (not principles: change them here)

- At most **8 tools**. Today there are 8: `search_project_knowledge`, `get_records`,
  `match_requirements`, `trace_impact`, `check_readiness`, `find_lessons`,
  `list_change_log`, `propose_changes`.
- One resource group, deployed by `infra/deploy.sh` from `infra/main.parameters.json`.
- No preview-only feature on the path of a Must demo feature.
- Python everywhere (service, jobs, evaluations, seeding).
- No secret stored in Azure or in CI: managed identities, a federated credential for the
  bot, OIDC federation for GitHub Actions.
- A model change is a parameter change, and only after `eval/choose_model.py` picks it.

## Constitution Check

| # | Principle | How this plan meets the gate | Pass |
|---|---|---|---|
| I | Planner owns what & when | `task` holds `planner_task_id` + title cache only; status, dates and assignees are read live (`planner.py`) | ✅ |
| II | PM decides | Only `propose_changes` writes, and only a Proposed row. `approvals.apply()` is reachable from card verbs, never from the model. | ✅ |
| III | Trust boundary | `identity.py` builds `Caller` from the verified activity. Every tool contract has `x-miles.injected_context`, and every tool call passes `ToolGate`, which fails closed without a caller. Untrusted content is wrapped by `content_guard.py` and screened by Prompt Shields first (`guardrails.py`). | ✅ |
| IV | Deterministic core | Trace, readiness RAG, permissions, link rules and redaction are SQL or Python; see the flow labels below | ✅ |
| V | Evidence and gaps | The agent's text format is `contracts/response.schema.json`; `cards.render_answer()` validates it before rendering | ✅ |
| VI | PM time | Approvals are single-tap cards; proactive messages are limited to approvers and opted-in digests | ✅ |
| VII | Isolate, minimise, audit | One project per tool call; Graph permissions below; `before_after` required by a CHECK constraint | ✅ |
| VIII | Measured | `tasks.md` maps every FR to `EV-*` / `CHK-*`; `scripts/check_traceability.py` runs in CI; Foundry's evaluators and red team gate releases; the model is chosen by its scores | ✅ |

## Architecture

```
 Teams (1:1, group chat, channel @Miles)
        │  activity (verified by Bot Service JWT)
        ▼
┌──────────────────────── Miles service (App Service, Python) ─────────────────────────┐
│ app.py          Teams endpoint (/api/messages), card verbs, /api/jobs/*              │
│ identity.py     Caller from activity → roles from SQL → authorize(caller, project, …)│
│ guardrails.py   Prompt Shields on the user's message and untrusted content           │
│ agent_runner.py Agent Framework loop with the Foundry agent; ToolGate runs each call │
│ tools/*         8 executors (7 read-only + propose_changes)                          │
│ background.py   answer within 3 s or "Working on it…", then replace it with the result│
│ approvals.py    approve / reject / expire / stale / apply / revert   ◄── only writer │
│ planner.py      Graph: read tasks live, create task, write Why note, sync; PlanGuard │
│ intake.py       intake mailbox → Evidence → change-impact flow                        │
│ content_guard   wraps untrusted text; flags instruction-like content                 │
│ cards.py        response contract → Adaptive Cards                                   │
└───────┬──────────────┬───────────────┬────────────────┬──────────────────────────────┘
        │              │               │                │
   Foundry agent   Azure SQL      Azure AI Search   Microsoft Graph
   (model, instr., (records,      (content,         (Planner, selected
    tool defs,      links, CRs)    records,          SharePoint sites,
    evals, traces)                 lessons)          intake mailbox)
        ▲
  Logic App (recurrence only) ──► /api/jobs/{intake-poll | planner-sync | ingest | digest | expire}
```

## Request flow (every feature reuses this)

| Step | Label | What happens |
|---|---|---|
| 1 | [Code] | Verify the activity: the Agents SDK checks the token's signature and that it is for the bot, and `app.py` that Bot Service issued it (R-24). From here the turn runs through `background.py`: answered within 3 s or acknowledged and finished later (see *Long turns*). Build `Caller(user_oid, tenant_id)` from `activity.from_property.aad_object_id`; reject other tenants. |
| 2 | [Code] | Resolve the project: channel → `project.channel_id`; chat → caller's projects; none or ambiguous → `project_picker` card. |
| 3 | [Code] | Load roles; no role → "I don't have any projects for you" and stop. |
| 4 | [Code] | Screen the user's text, and untrusted items without a stored verdict, with Prompt Shields (FR-PLT-018; emails and documents were screened when they arrived). A flagged user message stops here with a coded answer. Build the model input: the user's text, plus a **context block** (caller display name, role, project, surface, flagged sources) that is *descriptive only*. Untrusted content goes in `<untrusted_content>` blocks. |
| 5 | [AI] | Foundry agent reasons and calls tools (run by the Agent Framework, `FoundryAgent.run`). |
| 6 | [Code] | For each function call, `ToolGate`: check the tool's `x-miles.access` against the role, call `authorize()`, run the executor, return the JSON output. A call without a caller context fails the run. |
| 7 | [AI] | The agent returns a `response.schema.json` object. |
| 8 | [Code] | Validate the object, render the card, and save `last_response_id` in `agent_session`. |
| 9 | [Person] | If a proposal was made, the PM taps Approve or Reject. |
| 10 | [Code] | `approvals.apply()`: role, status, expiry, staleness, transaction, Planner calls, `before_after`, card update. |

## Long turns (FR-PLT-021)

Teams waits only a few seconds for the bot's reply, but an impact answer can take 45 s and
a kickoff apply about a minute. Every agent turn and slow card button therefore runs as a
task (`background.py`):

1. Done within 3 s: the answer is sent in the turn.
2. Otherwise Miles posts "Working on it…" (a button gets a working card), returns, and
   replaces that message with the result when the task ends, through a proactive call.
3. `agent_turn` records each activity ID once, so a Teams retry never starts a second
   run, on any instance.
4. A restart kills running tasks; the `expire` job replaces their message with an apology
   after 5 minutes and marks them Interrupted.

The Agents SDK's own state is in Blob Storage (managed identity, no keys); Miles's state
(conversation references, response chains, turns) is in SQL. App Service's *Always On* keeps
both web apps loaded, on B1 too: starting one takes minutes, far longer than Teams waits.

## Microsoft Graph and Teams permissions (least privilege)

`scripts/setup_apps.py` puts exactly the Application rows below on the two app
registrations, from `infra/graph-permissions.json` (a test keeps the two in step); the
Microsoft 365 admin consents to them with the links `deploy.sh` prints (quickstart §3).

| Permission | Type | Why | Scope limit |
|---|---|---|---|
| `Tasks.ReadWrite.All` | Application | Read plan tasks; create plans (kickoff), buckets and tasks; write the *Why* note | **Tenant-wide: Graph can't limit it to some plans (R-22).** Every call passes `PlanGuard` (only project plans, FR-PLT-022); denials are security events; IT security signs off (T039). **R-02**, **R-17**: confirm Planner app-only support; fallback is delegated via the protected account from the brief, which limits Miles to plans that account is in |
| `GroupMember.Read.All` | Application | Check who may start projects (`MILES_PM_GROUP_ID`) | read only |
| `Group.Create` | Application | Create each project's Microsoft 365 group at kickoff (`002`), with Miles as an owner | Miles can update and delete only the groups it owns (R-17 [VERIFY]); used only by `approvals.apply()` for an approved Kickoff and its rollback |
| `Team.Create` | Application | Turn the new group into the project's team | kickoff only |
| `Channel.Create` | Application | Create the project channel in the new team | kickoff only |
| `TeamsTab.Create` | Application | Add the project's plan as a tab in its channel | kickoff only |
| `TeamsAppInstallation.ReadWriteForTeam.All` | Application | Install Miles in each new project team, with its RSC permission consented (and, if turned on, make it available in a private channel; R-17 [VERIFY]) | kickoff only; Miles's own app only |
| `ChannelMember.ReadWrite.All` | Application | Only if private channels are turned on: add the form's people to a private project channel | kickoff only; people come only from the PM's form |
| `Channel.ReadBasic.All` | Application | Find a channel's files folder for the finish stage | read only |
| `Sites.Selected` | Application | Read project files for ingestion; create the project folders and file the documents | `write` granted on each **project team's site** (and a private channel's site) by the site-grant service, one new team at a time |
| `Sites.FullControl.All`, `Group.Read.All`, `Channel.ReadBasic.All`, `Application.Read.All` | Application, on the **site-grant service's own app registration only** (not Miles) | Grant Miles `write` on a new project team's site. `Application.Read.All` (read only) lists the groups the Miles app owns: Graph v1.0 does not list apps among a group's owners | only teams Miles owns, with the project alias prefix, less than 2 days old; grants only the Miles app (002 plan, FR-KO-020, CHK-25) |
| Intake mailbox: Exchange role *Application Mail.ReadWrite* | Exchange **RBAC for Applications**, not an Entra consent | Read the intake mailbox; move processed mail | a management scope that holds the intake mailbox only (quickstart §3.2, R-03). **Don't** consent Graph `Mail.ReadWrite` in Entra: that grant is tenant-wide, and Exchange adds it to the scoped role, so Miles could read every mailbox |
| `ChannelMessage.Read.Group` | Teams RSC (manifest) | Decision capture reads channel messages | only project teams, where Miles is installed at kickoff |
| Bot Service | – | Send messages and cards | bot type *Single Tenant*; its app lives in the Azure tenant and is multi-tenant, so Teams in the Microsoft 365 tenant can use it (R-24) |

Agent admins (builders) get Azure RBAC on the resource group and Foundry project only.
They hold no project role, so they cannot approve anything (FR-PLT-002).

## Email intake (FR-PLT-015)

1. Projects created by Miles get a plus address on the intake mailbox
   (`miles-intake+unicorn@…`), so their mail arrives there directly, with no admin step per
   project (R-17). Older projects with their own group address (`phoenix@…`) keep the
   Exchange mail-flow rule that Bcc's their mail to `miles-intake@…` (R-03).
2. Every minute, the Logic App calls `/api/jobs/intake-poll`. The service reads unread
   mail through Graph, maps `To`/`Cc` to `project.intake_address`, and stores an `Email`
   Evidence row with the body stripped to text and capped at 8,000 characters.
3. It starts the `001` flow as `requested_via = 'Email'`. The match card goes to the
   project's PM and deputy in personal chat.
4. Mail that matches no project is moved to `Unmatched` and logged; no reply is sent.

## Planner sync (FR-PLT-012)

Every 15 minutes, and before each digest: list the plan's tasks, upsert `task` rows (new
ones get a `TSK-` code and `created_by_cr_id = NULL`), refresh `title_cache`, and set
`deleted_in_planner` for tasks that have gone. No status is stored in `task`.

For **linked** tasks the same run then compares each task with `task_watch` (etag first),
records detected changes in `planner_change`, re-runs the readiness rules before and after
for the milestones they touch, and sends one `change_alert` card per project when
something needs the PM. A linked task missing from the plan is read on its own, so a task
moved to another plan is followed instead of being flagged deleted. Details:
[008 plan](../008-planner-alerts/plan.md).

## Content ingestion

`/api/jobs/ingest`, every 30 minutes: read changed files from each project site
(`Sites.Selected`), split them into chunks, embed them, and push them to `miles-content`
with `project_id`. Each file is upserted as `Document` Evidence. Records (requirements,
prerequisites, …) are pushed to `miles-records` when a proposal is applied, and approved
lessons to `miles-lessons`.

## Observability (FR-PLT-013)

- OpenTelemetry → Application Insights (`azure-monitor-opentelemetry`) and Foundry
  tracing on the same `correlation_id` (= Teams activity ID, or the CR code for jobs).
  The Agent Framework adds a span for the agent run, each model call and each tool call,
  with sensitive data (message text) turned off.
- Logged: tool name, project, caller OID, role, decision, latency, token counts.
  **Not logged:** message bodies, email bodies, document text.

## Portability (FR-PLT-017)

Everything environment-specific lives in `infra/main.parameters.json` and App Service
settings. Moving to another **subscription** means running `infra/deploy.sh` (which also
points both apps' federated credentials at the new managed identities), re-granting SQL
access to the new web app identity, and re-seeding; consent, site grants and the mailbox
scope stay, because the apps stay. Moving the **Azure tenant** also means new app
registrations (the deploy creates them), consent, the mailbox scope and a Teams app upload
in the Microsoft 365 tenant. Moving the **Microsoft 365 tenant** means all of quickstart
§3 there, plus groups and the mail-flow rule. Checklist:
[quickstart.md](quickstart.md#moving-to-another-subscription-or-tenant).

## Project structure

```
agent/                 instructions.md, agent.yaml (Foundry agent definition; miles and miles-fast)
src/miles_service/     app.py, background.py, state.py, config.py, credentials.py, graph.py, identity.py,
                       agent_runner.py, guardrails.py, approvals.py, planner.py, intake.py, content_guard.py,
                       cards.py, readiness.py, records.py, redaction.py, tools/,
                       service_auth.py (job and site-grant callers), site_grant.py (its own web app),
                       setup_pages.py (the page after admin consent)
db/                    schema.sql, queries/, seed/
eval/                  datasets/*.jsonl, checks.md, run_eval.py, foundry_eval.py,
                       choose_model.py, models.example.json, README.md
appPackage/            Teams manifest
infra/                 main.bicep, main.parameters.json, deploy.sh, graph-permissions.json
scripts/               check_traceability.py, publish_agent.py, setup_apps.py (app registrations),
                       setup_mailbox.ps1 (Exchange: Miles reaches the intake mailbox only)
.github/workflows/     ci.yml (every push), eval.yml (release gate on a test deployment)
tests/                 pytest unit tests
```
