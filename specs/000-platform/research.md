# Research: decisions and day-1 checks

Items marked **[VERIFY]** are assumptions that must be checked in the real tenant before
building on them. Each has a check, an owner (by role) and a fallback, so no single
finding can stop the build.

| ID | Status | Topic |
|---|---|---|
| R-01 | [VERIFY] | What Foundry *Publish to Teams* supports |
| R-02 | [VERIFY] | Planner with application permissions |
| R-03 | [VERIFY] | Shared intake mailbox route |
| R-04 | [VERIFY] | Subscription, region, models and quota |
| R-05 | [VERIFY] | Teams custom app approval |
| R-06 | Open | Hackathon tenant or our own |
| R-07 | Decided | Foundry agent API shape (azure-ai-projects 2.x) |
| R-08 | [VERIFY] | Approver-only card view in channels |
| R-09 | [VERIFY] | Reading channel messages for decision capture |
| R-10 | [VERIFY] | SharePoint ingestion with `Sites.Selected` |
| R-11 | Decided | No PMO role: the PM approves shared lessons |
| R-12 | Open | Real lessons (redacted) or synthetic only |
| R-13 | Open (pitch) | Azure cost compared with Copilot licences |
| R-14 | [VERIFY] | Azure SQL driver with managed identity on App Service |
| R-15 | Decided | Structured answer plus function calls |
| R-16 | [VERIFY] | Planner change notifications or delta with app permissions |
| R-17 | [VERIFY] | Kickoff workspace: channels, plans, tabs, folders and plus addresses with app permissions |

---

### R-01 · Foundry *Publish to Teams* capabilities [VERIFY]
- **Question**: Does the one-click publish support custom Adaptive Cards, channel
  @mentions and proactive messages?
- **What we know**: Microsoft documents a portal flow and a REST flow, and an Azure update
  says the feature is generally available. Community reports (late 2026) say replies are
  plain text and 1:1 only, with no custom cards and no channels.
- **Decision**: hybrid. A thin Agents SDK layer owns the Teams surface, and the Foundry
  agent owns the reasoning. See `docs/CONCEPT-REVIEW.md` §5.
- **Day-1 check**: publish the bare agent to Teams for the team only, and ask it a
  read-only question. This confirms the model, instructions and tools work end to end.
- **Owner**: Foundry agent & Teams app lead. **Fallback**: not needed; the hybrid path
  does not depend on it.

### R-02 · Planner with application permissions [VERIFY]
- **Question**: Can the app identity, with `Tasks.ReadWrite.All` (application), list,
  create and update tasks in the project plans?
- **Day-1 check**: with admin consent, `GET /planner/plans/{id}/tasks`, then create a task
  and update its details (description) in the Phoenix plan.
- **Owner**: SQL, tools & access lead. **Fallback**: the protected Miles account from the
  brief, used with delegated permissions for Planner calls only (token kept in Key Vault).

### R-03 · Shared intake mailbox [VERIFY]
- **Question**: Can an Exchange mail-flow rule Bcc project-address mail to
  `miles-intake@`, and can RBAC for Applications limit the app's `Mail.ReadWrite` to that
  one mailbox?
- **Day-1 check**: send mail to `phoenix@`; confirm a copy arrives in the intake mailbox
  with the original `To` header. Confirm that the app can read the intake mailbox and gets
  403 on any other mailbox.
- **Owner**: Solution architect / IT. **Fallback**: the brief's protected account as
  group owner receiving group mail, read with delegated `Mail.Read`.

### R-04 · Subscription, region, models and quota [VERIFY]
- **Question**: Which subscription (organiser credits or our own), which region, and
  which chat and embedding models are allowed, with how much quota?
- **Day-1 check**: create the Foundry project and deploy the chat and embedding models
  named in `infra/main.parameters.json`; run one structured-output call with tools.
- **Owner**: Project lead. **Fallback**: the next allowed region or model. Only the
  parameter file changes (FR-PLT-017).

### R-05 · Teams custom app approval [VERIFY]
- **Day-1 check**: upload `appPackage/` to the demo tenant (org catalogue or custom app
  upload for the demo users).
- **Owner**: Project lead with the tenant's Teams admin. **Fallback**: custom-app upload
  limited to the demo users through an app setup policy.

### R-06 · Hackathon tenant or our own (open)
- Decides how much tenant setup is redone. IT has confirmed account and group setup in
  our tenant. Both paths are scripted; see `quickstart.md` → *Moving to another
  subscription or tenant*.

### R-07 · Foundry agent API shape (decided)
- Checked against the `azure-ai-projects` **2.12.1** package:
  - Create or update the agent with
    `project_client.agents.create_version(agent_name, definition=PromptAgentDefinition(model=..., instructions=..., tools=[FunctionTool(name, parameters, strict=True, description=...)], text=...))`.
  - Run it with `project_client.get_openai_client().responses.create(input=..., previous_response_id=..., extra_body={"agent_reference": {"name": "miles", "type": "agent_reference"}})`.
  - The service executes each `function_call` output item and replies with
    `{"type": "function_call_output", "call_id": ..., "output": "<json>"}`.
- Implemented in `scripts/publish_agent.py` and `src/miles_service/agent_runner.py`.
  Re-check if the SDK major version changes.

### R-08 · Approver-only card view in channels [VERIFY]
- **Question**: Does Universal Actions `refresh.userIds` show the Approve version of a
  card only to the PM and deputy in a channel? (The limit is 60 user IDs.)
- **Fallback**: everyone sees the Approve button, and non-approvers who tap it get "Only
  the PM or deputy can approve this". This is safe either way, because the role is
  checked in `approvals.apply()`.

### R-09 · Reading channel messages for decision capture [VERIFY]
- **Question**: Can Miles read the recent messages of the channel it was @mentioned in,
  using the Teams **RSC** permission `ChannelMessage.Read.Group` (only teams where it is
  installed)? Does that API need Microsoft's protected-API approval in this tenant?
- **Day-1 check**: install the app in the Phoenix team, consent to the RSC permission, and
  call `GET /teams/{id}/channels/{id}/messages` with the app token.
- **Owner**: Foundry agent & Teams app lead. **Fallback**: capture from the **thread**
  Miles was @mentioned in (reply chain only), or from text the PM pastes.

### R-10 · SharePoint ingestion with `Sites.Selected` [VERIFY]
- **Day-1 check**: the site-grant workflow grants `write` on a new project team's site to
  the app (`POST /sites/{id}/permissions`), and the app lists the library's files and
  creates a folder in the project channel's folder (002).
- **Fallback**: upload the demo documents to the index directly from `db/seed/`.

### R-11 · Who approves shared lessons (decided)
- There is no PMO role. The PM (or deputy) of the source project approves sharing a
  lesson with all projects, on the close-out card (`007`). The prepared starter lessons
  are approved by the demo PM when they are seeded.

### R-12 · Real or synthetic lessons (open)
- Default: **synthetic only** for the hackathon. Real lessons need the redaction step
  (`007`) and the agreement of the PMs whose projects they come from.

### R-13 · Cost comparison (open, pitch only)
- Measure tokens, Search, SQL and App Service cost over the evaluation run
  (`NFR-PLT-02`, CHK-17) before claiming any saving against Microsoft 365 Copilot
  licences.

### R-14 · Azure SQL driver with managed identity [VERIFY]
- **Default**: `mssql-python` with `Authentication=ActiveDirectoryMSI`.
- **Fallback**: `pyodbc` + ODBC Driver 18 with an access token from `azure-identity`.

### R-15 · Structured answer plus function calls (decided)
- The agent definition sets the text format to the JSON schema in
  `contracts/response.schema.json`. If the chosen model rejects that combination, the
  service validates the final text against the schema and retries once with the
  validation error. After that it shows a safe fallback answer (FR-PLT-010).

### R-16 · Planner change notifications or delta [VERIFY]
- **Question**: Can the app learn about Planner task changes without polling? As far as
  we know, Microsoft Graph change notifications do not cover Planner tasks, and the
  Planner delta query is beta and works with delegated permissions only.
- **Day-1 check**: in the Graph docs and with the app token, try a subscription on a
  Planner task resource and the plan tasks delta query.
- **Decided default**: poll every 15 minutes in `planner-sync` and compare etags
  (`008`). If an app-only push or delta works, it replaces only the listing step.
- **Owner**: Data lead.

### R-17 · Kickoff workspace with app permissions; project teams; private channels [VERIFY]
- **Decided** (user, 2026-12-17): every project gets **its own private team** and a
  project channel (*Delivery*), **standard by default**. A **private channel** is an
  opt-in that stays off (`MILES_ALLOW_PRIVATE_CHANNELS=false`) until checks 7 to 9 pass.
  This replaces the earlier shared delivery team.
- **What we found (2026-12-17, to confirm on day 1)**:
  - Graph creates teams app-only: a Microsoft 365 group with `Group.Create`, then
    `POST /teams` with `group@odata.bind` (`Team.Create`); team creation is asynchronous.
    `Group.Create` lets an app manage and delete groups it owns.
  - Each new team has its **own SharePoint site**, set up in the background; Graph calls to
    it can return 404 for a while. `Sites.Selected` gives an app no access to a site it
    created; a separate grant is needed. Hence the finish stage and the site-grant
    workflow (002 plan).
  - Private channels: created app-only with members in the same request (at least one
    owner; members must be team members); each has its own site. **Apps in private
    channels** were announced (MC1197145), with a rollout pause reported in March 2026;
    bots are reported to receive @mentions there, but RSC does not deliver all private
    channel messages. **Planner tabs** in private channels: no current confirmation.
- **Day-1 checks**, with the app token in a test tenant:
  1. Create a group with Miles's service principal and a user as owners, then a team from
     it; time it. Then delete it with Miles's token (no `Group.ReadWrite.All`).
  2. The tenant's group **naming policy**, **creation restrictions** and **expiry
     policy**: do they apply to app-created groups, and what name does the team get?
  3. Install Miles in the new team with its RSC permission consented; @Miles in the
     Delivery channel; post a proactive card to it.
  4. Create a plan owned by the group; add the Planner tab to the Delivery channel; a
     colleague outside the team cannot open the plan.
  5. Request `filesFolder` until it answers; time it; run the site-grant workflow; create
     a folder and upload a file with Miles's token.
  6. Receive a file sent to Miles in personal chat (`supportsFiles`) and download it.
  7. (Private opt-in) Create a private channel in the new team with an owner and a member.
  8. (Private opt-in) Add Miles to it; @Miles in it; post to it.
  9. (Private opt-in) Planner tab in it; its site and the site-grant workflow with the
     channel ID; reading its messages for decision capture (`004`).
  10. Is **plus addressing** on for the intake mailbox, so `miles-intake+unicorn@…`
      arrives with the original `To` header?
- **Fallbacks**: Miles cannot create or delete teams → the brief's protected account
  creates them, or an admin creates the team and Miles reuses it (User Story 3); naming
  policy → show the final name on the welcome post; no site-grant workflow → the admin
  grants each new team's site by hand when Miles asks; private channel checks fail →
  leave private channels off (Miles in a private channel not allowed → personal chat; no
  Planner tab → a website tab); no plus addressing → the brief's per-project group address
  with the mail-flow rule.
- **Owner**: Foundry agent & Teams app lead, with the tenant admin.

