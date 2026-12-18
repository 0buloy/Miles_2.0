# Concept review: from the v0.6 idea brief to a spec-driven Foundry agent

Source: *Miles Idea Concept Brief v0.6* (Hack to Build Wave II, 09 December 2026).
Goal of this review: keep what helps project managers, remove what doesn't belong in an
agent spec, and fill the gaps that would otherwise surface during the build.

The result is the specs in `specs/` and the principles in `.specify/memory/constitution.md`.

## 1. Kept as is

| From the brief | Where it lives now |
|---|---|
| The core idea: Planner holds *what & when*, Miles holds *why* | Constitution I |
| PM approves every change; members are read-only | Constitution II, `000-platform` |
| "AI only at the edges": AI matches, the PM confirms, SQL traces, AI explains | Constitution IV, `001-change-impact` |
| Azure SQL with one `Link` table and a recursive trace query | `000-platform/data-model.md`, `db/` |
| Emails and chat are information, never instructions | Constitution III |
| Change impact, kickoff with lessons, decision capture | `001`, `002`, `004` |
| Phoenix and Unicorn as the demo projects, with synthetic data | `000-platform/quickstart.md` |
| A test set of sample changes with expected impact | `eval/` |

## 2. Removed from the spec (keep them in the pitch deck)

| Item | Why it doesn't belong in the agent spec |
|---|---|
| Comparison table with Planner Agent and Microsoft 365 Copilot | It is positioning for the jury. Its one rule ("don't rebuild Planner") is now Constitution I. |
| Value and cost estimates with `[X]` placeholders | They are pitch numbers. The measurable parts became success criteria (`SC-*`) with an evaluation method. |
| Team and roles, timeline, submission | Project management of the hackathon, not behaviour of the agent. |
| "Agent admins" and "Customer / guest" rows in the role table | They are not Miles users. They became security requirements: no guest access (`FR-PLT-002`), and admins have no approval rights (`FR-PLT-008`). |
| Open questions | Moved to `specs/000-platform/research.md` as **[VERIFY]** items with an owner and a fallback. |

## 3. Simplified

| Brief v0.6 | Now | Why |
|---|---|---|
| Tools in **Azure Functions**, plus a separate bot | One Python **Miles service** (App Service) runs the Teams endpoint, the Foundry agent loop, the tool executors and the approval handler | One fewer runtime to deploy and secure. Because the service executes Foundry *function tools* itself, the caller identity comes from the Teams token, so "the agent is never trusted to say who is asking" is built in rather than a convention. |
| Foundry IQ knowledge base / built-in Azure AI Search tool | Search is a Miles tool (`search_project_knowledge`) that applies the project filter in code | Built-in tools cannot apply a per-user filter that the model can't change. Foundry IQ stays optional. |
| A dedicated, licensed **Miles user account** that owns every group and receives group email | The **app identity** with Graph application permissions, plus one **shared intake mailbox** that gets a copy of project email through an Exchange mail-flow rule | No password, MFA or Conditional Access exception to protect, and no licence. Mailbox access is scoped to that one mailbox (RBAC for Applications). The brief's account remains the fallback if this fails the day-1 check (`research.md` R-03). |
| Approval described as part of "Miles tools" | **Approval is not a tool.** The model can only call `propose_changes`; a card-submit handler in code checks the role, the expiry and staleness, then applies the change | The model cannot reach the write path at all, even under prompt injection. |
| About six tools | Exactly 8 tools, listed in `000-platform/contracts/tools/` | Each one is small and read-only, except `propose_changes`. |
| A Logic App turns project emails into proposed changes | The service reads the intake mailbox itself; the Logic App is only a **scheduler** that calls `/api/jobs/*` (intake poll, Planner sync, ingestion, digest, expiry) | All rules in one place, with one test surface, and the Logic App holds no mailbox connection that would need a user account. |

## 4. Added (gaps in v0.6)

### New PM features
| Feature | How it helps PMs | Spec |
|---|---|---|
| **Kickoff creates the workspace** (added after review) | One kickoff form ([template](kickoff-template.md)) and one Approve create the project's own team and project channel, its Planner plan with dated tasks, the linked records, folders, roles and project email. The brief assumed the Team and plan already existed. | `002` |
| **One team per project** (added after review) | Each project gets its own private team with a *Delivery* channel (standard by default; a private channel is an opt-in, off until the tenant checks pass). The team is the privacy boundary, and deleting it undoes a failed kickoff. Miles creates teams with the app's own identity (`Group.Create`, `Team.Create`) instead of the brief's dedicated user account, and a small site-grant workflow gives Miles access to each new team's files, so Miles never needs access to every site. The PM sends the proposal and BOM in personal chat, so no shared folder is needed. | `002`, R-17 |
| **Milestone readiness**: "Are we ready for UAT?" | A green/amber/red answer with the open prerequisites, overdue blockers and risks, in seconds and read-only. It fits the name *Miles*. | `003` |
| **Unlinked-task digest** | A weekly card listing tasks with no "why", with suggested links to approve in one tap. It keeps impact answers complete (the brief's risk "links are incomplete"). | `005` |
| **Change log / baseline diff**: "What changed since kickoff and why?" | Ready-made input for steering meetings and change orders, built from the approval audit trail that already exists. | `006` |
| **Planner change alerts** (added after review) | Miles notices when a linked task's date, bucket, plan or completion changes, works out in code what that does to milestones, and alerts the PM only when it matters. Questions also see recent changes. | `008` |
| **Close-out lesson drafting** | Grows the lessons library from real projects instead of a prepared set, with customer details removed and one PM approval to share. | `007` (spec only for the hackathon) |

### Missing design details
- **Typed links** (`implements`, `requires`, `gates`, `threatens`, …) and a trace with
  a depth limit and cycle protection, so impact answers are explainable path by path.
- **New entities:** `Prerequisite`, `Milestone` and `Evidence`. Evidence is the source
  behind every citation.
- **Proposal lifecycle:** Proposed → Approved / Rejected / Expired → Applied / Failed
  → Reverted, with idempotent apply and a stale-proposal check.
- **Planner sync:** detects deleted tasks and tasks added directly in Planner, which feeds
  the digest.
- **Match step:** returns the top 3 candidates plus "new requirement" and "not a change",
  so the PM's confirmation is a single tap.
- **"Why" in Planner:** every task Miles creates carries a short *Why* note (for example
  `Why: REQ-004 Single sign-on for all users`), so people who live in Planner see the
  reason too.
- **Response contract:** every answer has `confidence`, `sources[]` and `gaps[]`.
- **Teams RSC permission** to read channel messages only in teams where Miles is
  installed, instead of tenant-wide read.
- **Non-functional targets:** latency, cost per request, logging, retention and
  portability between subscriptions.
- **Evaluation plan:** accuracy, injection and access-control sets, plus a traceability
  script that links every requirement to a test.

### Modern platform choices (added after review)
| Upgrade | What it changes | Where |
|---|---|---|
| **Microsoft Agent Framework** runs the agent loop | The agent stays a Foundry prompt agent; MAF (generally available for Python) calls it, runs the tool loop, retries and traces. Every tool call passes one gate in code that injects the caller and checks the role, and fails closed without it. We no longer maintain a hand-written loop. | `agent_runner.py`, R-07 |
| **No secrets** | The bot's app registration trusts a managed identity through a federated credential, for Teams and for Graph. Key Vault is gone; CI signs in to Azure with OIDC. | FR-PLT-014, R-18 |
| **Prompt Shields** as a second layer | Foundry's guardrail policy on every chat deployment, plus a Prompt Shields check in code before the model runs: a jailbreak in the user's message stops the turn; flagged documents are marked and reported to the PM. The first layer ("documents are data", propose-only) stays. | FR-PLT-018, R-19 |
| **Model chosen by evaluation** | No model name is fixed in the design. Each candidate runs the full evaluation; the cheapest that meets every threshold is used, with an optional smaller model for scheduled job turns. | FR-PLT-019, R-04 |
| **Foundry evaluators and red team in CI** | Foundry's intent resolution, task adherence and tool call accuracy grade our evaluation responses, and the AI Red Teaming Agent attacks the published agent, before each release. | FR-PLT-020, R-20 |

Watched, not adopted yet (R-21): Foundry hosted agents (preview), an MCP server for the
tools (per-user identity to MCP is uneven), kickoff as a MAF workflow, and Miles in
Microsoft 365 Copilot chat.

## 5. Teams delivery: why the hybrid path

Foundry can publish an agent straight to Teams and Microsoft 365 Copilot. Public reports
(to verify on day 1, `research.md` R-01) say that route gives **plain-text replies in 1:1
chat**, with no custom Adaptive Cards, no channel @mentions and no proactive messages.
Miles needs all three: Approve cards, `@Miles` in channels, and digests.

So:
- The **agent lives in Foundry**: model, instructions, tool definitions, guardrails,
  evaluations, red teaming and tracing.
- A **thin Teams layer** (Microsoft 365 Agents SDK, Python) handles identity, cards,
  @mentions and proactive messages, and calls the Foundry agent.
- One-click *Publish to Teams* is used as a **day-1 smoke test** of the agent's answers,
  not as the product surface.

## 6. Open questions carried forward

See `specs/000-platform/research.md` for each item, with its owner and fallback.
1. Azure subscription or credits from the organisers; allowed regions and which candidate
   models they offer (the model itself is chosen by evaluation).
2. Hackathon tenant or our own tenant (this decides how much setup is redone, see the
   portability section of `000-platform/quickstart.md`).
3. Teams admin approval for a custom app in the demo tenant.
4. Real lessons with names removed, or synthetic only.
5. Pay-as-you-go Azure cost compared with Microsoft 365 Copilot licences (pitch only).
