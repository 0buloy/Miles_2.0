# Miles

**Planner tracks *what* and *when*. Miles remembers *why*. So when a client asks for a
change, the PM sees what breaks and approves the fix in one tap.**

Miles is a **change-impact agent** for delivery project managers, in Microsoft Teams and
built on Microsoft Foundry. It keeps the link between every Planner task and the
requirement, decision, prerequisite, risk or lesson behind it. It is not an "AI project
manager": the PM decides, and Miles does the tracing, the evidence and the paperwork.

### The moment it is built for

A client email says *"Can we add SSO for contractors too?"* Today the PM digs through
emails, documents and Planner to work out what that touches, and the change often slips
in unrecorded (scope creep, lost margin). With Miles:

1. The PM forwards the email or asks in Teams.
2. Miles matches it to the requirement and traces the affected tasks, milestones and
   risks in code, citing its sources and saying what it could not check.
3. The PM taps **Approve**. Planner is updated and the change log records who approved
   what, when and why.

Target: from question to impact view in under 2 minutes ([SC-IMP-03](specs/001-change-impact/spec.md)).

### Why not Copilot or the Planner agent?

They summarise what they can see. Miles keeps **typed links** (`implements`, `requires`,
`gates`, `threatens`, …), so the same change always gives the same traced impact, path by
path, with sources. And nothing changes without the PM's tap.

## What Miles does

The first three rows are the demo; the rest are the roadmap. How to pitch and demo it:
[Positioning](docs/CONCEPT-REVIEW.md#1-positioning-for-the-jury).

| Ask Miles | You get | Spec |
|---|---|---|
| "The customer wants SSO for contractors too. What does that affect?" (or forward the email) | The matched requirement, the traced impact with sources and gaps, and one proposal to approve | **Demo 1** · [001](specs/001-change-impact/spec.md) |
| "Are we ready for UAT?" | Red / Amber / Green, computed in code, with the reasons and fixes to approve | **Demo 2** · [003](specs/003-milestone-readiness/spec.md) |
| "@Miles kick off a new project" | A kickoff form ([template](docs/kickoff-template.md)); after one Approve, the project's own private team with a Delivery channel, a Planner plan only its people can open, with dated tasks, linked requirements, prerequisites and risks (with lessons from past projects), folders, roles and project email | **Demo 3** · [002](specs/002-kickoff/spec.md) |
| *(opt-in)* someone moves a date, completes, reopens, moves or deletes a linked task in Planner | Within 20 minutes, one card if it puts a milestone at risk or breaks a link; "What changed in Planner this week?" also works | [008](specs/008-planner-alerts/spec.md) |
| "@Miles capture the decisions from this channel" | Decision records linked to what they affect, proposed to the PM | [004](specs/004-decision-capture/spec.md) |
| *(weekly, opt-in)* | A digest of Planner tasks with no *why*, with suggested links | [005](specs/005-unlinked-digest/spec.md) |
| "What changed since kickoff, and why?" | Every approved change with its reason, source and approver; scope delta | [006](specs/006-change-log/spec.md) |
| "@Miles close out Phoenix" | Draft lessons with customer details removed; the PM picks which to share with all projects | [007](specs/007-closeout-lessons/spec.md) |

**Miles proposes; the PM decides.** The model's only write is a proposal. A change is
applied only when the project's PM taps *Approve* on the card, and the approval is checked
in code ([constitution](.specify/memory/constitution.md), principle II).

## How it is built

```
Teams ──► Miles service (Python, App Service) ──► Foundry agent "miles" (model + instructions + 8 function tools)
            │  identity & roles from the Teams token            │   guardrail policy on the model
            │  Prompt Shields on untrusted content              │
            │  Agent Framework loop; ToolGate runs each call ◄──┘ function calls
            │  tool executors, approvals, cards
            ├─► Azure SQL (records + Link table, recursive trace)
            ├─► Azure AI Search (project content, records, lessons)
            └─► Microsoft Graph (Planner, intake mailbox, channel messages, project sites)
Scheduler Logic Apps ──► POST /api/jobs/{intake-poll | planner-sync | ingest | digest | expire}
Site-grant service    ◄── the service, once per new project team (grants Miles that team's site)
```

No secrets anywhere: the bot signs in with a federated credential that trusts its managed
identity, and CI signs in to Azure with OIDC. Azure and Microsoft 365 are in separate
tenants: Miles's apps live in the Azure tenant next to those identities and are consented
in the Microsoft 365 tenant, still with no secret (`research.md` R-24). The model is whichever candidate passes the
evaluation at the lowest cost, not a fixed name; Foundry's agent evaluators and red team
run next to our own cases before a release.

Why this shape (and what changed from the v0.6 brief): [docs/CONCEPT-REVIEW.md](docs/CONCEPT-REVIEW.md).
Architecture, permissions and constraints: [specs/000-platform/plan.md](specs/000-platform/plan.md).

## Repository map

| Path | What it is |
|---|---|
| `.specify/memory/constitution.md` | The 8 principles every spec and plan is checked against |
| `docs/CONCEPT-REVIEW.md` | Positioning and demo for the jury; what was kept, removed, simplified and added from the brief |
| `specs/000-platform/` | Shared platform: spec, plan, research (**[VERIFY]** items), data model, quickstart, tasks, contracts (tools, response, cards) |
| `specs/001…008/` | One folder per feature: `spec.md`, `plan.md`, `tasks.md` |
| `agent/` | Foundry agent definition (`agent.yaml`) and system prompt (`instructions.md`) |
| `src/miles_service/` | The Miles service; deterministic parts are implemented, Graph/SQL/Search calls are stubs that name their task ID |
| `db/` | T-SQL schema, the trace / readiness / link-health / change-log queries, synthetic seed data |
| `eval/` | 74 evaluation cases, 30 checks, thresholds, harness, Foundry evaluators and red team, model choice |
| `appPackage/` | Teams app manifest (placeholders, built by `scripts/build_app_package.py`) |
| `infra/` | Bicep for one resource group, parameters example, `deploy.sh` |
| `scripts/` | App registrations, intake mailbox, Teams app build and upload, agent publish, DB apply, seed, traceability check |
| `tests/` | Unit tests for the deterministic core |

## Working with the specs (Spec Kit)

1. A change starts in the feature's `spec.md` (user story, `FR-…`, `SC-…`), never in code.
2. Its `plan.md` passes the **Constitution Check** table.
3. `tasks.md` maps each task to the FRs and to evaluation cases (`EV-…`) or checks (`CHK-…`).
4. `python scripts/check_traceability.py` must pass: every requirement has a case or check,
   and every user story takes the PM 3 steps or fewer.

## Run the checks locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

```bash
python scripts/check_traceability.py
```

```bash
python eval/run_eval.py --all --dry-run
```

```bash
python scripts/publish_agent.py --dry-run
```

```bash
python eval/foundry_eval.py quality --dry-run
```

```bash
sqlfluff lint db/
```

```bash
pytest
```

## Deploy

Follow [specs/000-platform/quickstart.md](specs/000-platform/quickstart.md): parameters →
`infra/deploy.sh` (one run; it also creates Miles's app registrations) → Microsoft 365
setup (two consent links, the intake mailbox and the Teams app) → database and seed → publish the agent →
smoke test → evaluate. Moving to another subscription or tenant is at the end of the same
file.

## Status

Specs, contracts, schema, evaluation sets and the deterministic core (roles, trace rules,
readiness, redaction, proposal validation, cards, the Agent Framework loop with its tool
gate, Prompt Shields handling, model choice, background replies for long turns, the
Planner scope guard) are written and tested. The
integrations (Graph, SQL, Search, approvals apply) are stubs; `specs/*/tasks.md` lists the
work. In Teams, Miles so far answers whether it is connected. Day-1 checks that could change the design are the **[VERIFY]** items in
[research.md](specs/000-platform/research.md).
