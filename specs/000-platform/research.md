# Research: decisions and day-1 checks

Items marked **[VERIFY]** are assumptions that must be checked in the real tenant before
building on them. Each has a check, an owner (by role) and a fallback, so no single
finding can stop the build.

| ID | Status | Topic |
|---|---|---|
| R-01 | [VERIFY] | What Foundry *Publish to Teams* supports |
| R-02 | [VERIFY] | Planner with application permissions |
| R-03 | [VERIFY] | Email intake: shared mailbox, plus addresses and the older-project rule |
| R-04 | [VERIFY] | Subscription, region and quota; models chosen by evaluation |
| R-05 | [VERIFY] | Teams custom app approval |
| R-06 | Open | Hackathon tenant or our own |
| R-07 | Decided | Foundry agent API shape; Microsoft Agent Framework runs the loop |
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
| R-18 | Decided + [VERIFY] | Secretless bot: federated identity credential on a managed identity |
| R-19 | Decided + [VERIFY] | Prompt Shields and the guardrail policy |
| R-20 | Decided + [VERIFY] | Foundry agent evaluators and AI red teaming in CI |
| R-21 | Watch | Later: hosted agents, MCP tools, kickoff as a workflow, Microsoft 365 Copilot |
| R-22 | Decided + sign-off | Planner permission is tenant-wide: guard, monitoring, fallback |
| R-23 | Watch | Agent 365 agent user: Miles with its own Microsoft 365 account |
| R-24 | [VERIFY] | Azure and Microsoft 365 in different tenants |
| R-25 | Open (decide by evaluation) | Vector search: keep Azure AI Search or move it into Azure SQL |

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
  brief, used with delegated permissions for Planner calls only (token kept in a Key Vault added for this fallback only; FR-PLT-014 reopened).

### R-03 · Email intake: one shared mailbox, two routes [VERIFY]
- **Design**: Miles has no mailbox of its own. One shared, unlicensed mailbox
  (`miles-intake@…`) receives project email; nobody signs in to it. People loop Miles in
  by putting the project's address in To or Cc. Answers go to Teams, never by email, so
  Miles needs no `Mail.Send`.
  - **Projects created by Miles** (`002`): the project address is a plus address on the
    intake mailbox (`miles-intake+unicorn@…`, FR-KO-017), so mail arrives directly with
    no admin step per project.
  - **Older projects** with their own group address (`phoenix@…`): an Exchange mail-flow
    rule Bcc's their mail to the intake mailbox.
  - Intake maps the `To`/`Cc` address to exactly one project (`intake.project_for_recipients`);
    no match or several matches go to the *Unmatched* folder.
- **Question**: Does plus addressing deliver `miles-intake+unicorn@…` with the original
  `To` header? Does the mail-flow rule keep the original `To` on the Bcc copy? Can RBAC
  for Applications limit the app's `Mail.ReadWrite` to the intake mailbox?
- **Day-1 checks**:
  1. Send mail to `miles-intake+unicorn@…`; confirm it lands in the intake mailbox with
     that address in `To` (also R-17 check 10).
  2. Send mail to `phoenix@…`; confirm the Bcc copy arrives with `phoenix@…` in `To`.
  3. Send one mail to both `phoenix@…` and `miles-intake+unicorn@…`; confirm it goes to
     *Unmatched* and is not filed under either project.
  4. With the app token, read the intake mailbox; confirm 403 on any other mailbox.
- **Owner**: Solution architect / IT.
- **Fallbacks**: no plus addressing → a per-project group address with the mail-flow
  rule, set up by IT at kickoff; the mail-flow rule or the RBAC scope fails → the brief's
  protected account as group owner receiving group mail, read with delegated `Mail.Read`.
  Later, an Agent 365 agent user may replace that account (R-23).

### R-04 · Subscription, region, models and quota [VERIFY]
- **Question**: Which subscription (organiser credits or our own), which region, and
  which chat and embedding models are allowed, with how much quota?
- **Decided: the model is chosen by evaluation, not by name** (FR-PLT-019). No model is
  written into the specs or code. Candidates: the newest chat model the region offers,
  the one in production, and a smaller, cheaper one for the `fast` role (scheduled job
  turns only: digest suggestions and alert summaries). Each is deployed to a test
  deployment, the agent is published on it, and the full evaluation runs: our cases,
  Foundry's evaluators and the red team. `eval/choose_model.py` keeps the cheapest model
  per change-impact check that meets every threshold; a missing result is a failure.
  Re-run when a new model reaches the region, and at least each quarter.
- **Day-1 check**: create the Foundry project and deploy the candidates in
  `eval/models.json`; run one structured-output call with tools on each.
- **Owner**: Project lead. **Fallback**: the next allowed region, or keep the current
  model. Only the parameter file changes (FR-PLT-017).

### R-05 · Teams custom app approval [VERIFY]
- **Day-1 check**: upload `appPackage/` to the demo tenant (org catalogue or custom app
  upload for the demo users).
- **Owner**: Project lead with the tenant's Teams admin. **Fallback**: custom-app upload
  limited to the demo users through an app setup policy.

### R-06 · Hackathon tenant or our own (open)
- Decides how much tenant setup is redone. IT has confirmed account and group setup in
  our tenant. Both paths are scripted; see `quickstart.md` → *Moving to another
  subscription or tenant*.
- Our Azure subscription and our Microsoft 365 are in **different tenants**; see R-24
  before choosing.

### R-07 · Foundry agent API shape (decided)
- Checked against the `azure-ai-projects` **2.12.1** package:
  - Create or update the agent with
    `project_client.agents.create_version(agent_name, definition=PromptAgentDefinition(model=..., instructions=..., tools=[FunctionTool(name, parameters, strict=True, description=...)], text=...))`.
  - Under the hood a run is `project_client.get_openai_client().responses.create(input=..., previous_response_id=..., extra_body={"agent_reference": {"name": "miles", "type": "agent_reference"}})`.
  - Each `function_call` output item is executed in the service and answered with
    `{"type": "function_call_output", "call_id": ..., "output": "<json>"}`. Since the
    upgrade below, the Agent Framework does this exchange for us.
- Implemented in `scripts/publish_agent.py`. Re-check if the SDK major version changes.
- **The loop runs on the Microsoft Agent Framework** (`agent-framework-core` 1.28,
  `agent-framework-foundry` 2.1; MAF 1.0 for Python is generally available). The agent
  stays a Foundry prompt agent: `FoundryAgent(project_endpoint, agent_name,
  agent_version, tools=..., middleware=[ToolGate])` sends the `agent_reference` itself,
  runs the function-call loop, maps a Responses ID given as `conversation_id` to
  `previous_response_id`, retries, and emits OpenTelemetry spans. We stop maintaining a
  hand-written loop.
- **How the trust boundary is kept**: the agent in Foundry owns the tool declarations;
  the service gives MAF local stand-ins that refuse to run. Every call is answered by
  `ToolGate` (a function middleware) with `ToolRegistry.execute`, which validates the
  arguments, checks role and project, and runs the executor with the caller from the
  Teams activity (passed as `function_invocation_kwargs`, never by the model). A call
  without that context fails the whole run (`MiddlewareFailure`). Tested with a fake chat
  client under MAF's real loop (`tests/test_agent_runner.py`).
- [VERIFY] With `FOUNDRY_AGENT_VERSION` empty, the call goes to the latest version. Pin
  the version printed by `publish_agent.py` in production.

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
      arrives with the original `To` header? (Same as R-03 check 1.)
- **Fallbacks**: Miles cannot create or delete teams → the brief's protected account
  creates them, or an admin creates the team and Miles reuses it (User Story 3); naming
  policy → show the final name on the welcome post; no site-grant workflow → the admin
  grants each new team's site by hand when Miles asks; private channel checks fail →
  leave private channels off (Miles in a private channel not allowed → personal chat; no
  Planner tab → a website tab); no plus addressing → the brief's per-project group address
  with the mail-flow rule.
- **Owner**: Foundry agent & Teams app lead, with the tenant admin.

### R-18 · Secretless bot: federated identity credential (decided + [VERIFY])
- **Decided**: the bot keeps its single-tenant app registration (it holds the Graph
  application permissions, the `api://<app id>` audience the scheduler uses, and the
  identity the site-grant workflow grants). The registration gets **no client secret**.
  It trusts a user-assigned managed identity (`<base>-bot-id`, attached to the web app)
  through a **federated identity credential** (issuer
  `https://login.microsoftonline.com/<tenant>/v2.0`, subject = the identity's object ID,
  audience `api://AzureADTokenExchange`). `deploy.sh` creates it and keeps it pointed at
  the current identity. Key Vault is removed: nothing is left to store.
- **Teams**: the Microsoft 365 Agents SDK (`microsoft-agents-authentication-msal` 1.11)
  supports `AUTHTYPE=FederatedCredentials` with `FEDERATEDCLIENTID` = the managed
  identity's client ID. Checked against the package: the setting loads
  (`tests/test_secretless.py`).
- **Graph**: `credentials.app_credential()` builds a `ClientAssertionCredential` for the
  bot app whose assertion is a managed-identity token for `api://AzureADTokenExchange`.
- **Local development**: a managed identity isn't available on a laptop, so a dev tunnel
  run uses a secret of a separate dev app registration from a local `.env`
  (`MILES_DEV_CLIENT_SECRET` and the Agents SDK `CLIENTSECRET`). The service refuses a dev
  secret inside App Service.
- **Day-1 checks**: a Teams message reaches the bot and the reply arrives; a Graph call
  (list the plan's tasks) works; `az ad app credential list` is empty (CHK-05).
- **Fallback**: a certificate in the app registration, held by the web app (still no
  shared secret). Only if both fail: a client secret, rotated by script, and FR-PLT-014
  reopened.
- **Not chosen**: a bot whose identity *is* the managed identity (`UserAssignedMSI`
  bot type). It removes the app registration, but Graph consent, the scheduler's token
  audience and the site-grant workflow all name the app, so it would move the work rather
  than remove it.

### R-19 · Prompt Shields and the guardrail policy (decided + [VERIFY])
- **Two layers, both in place**:
  1. **Guardrail policy** on every chat deployment (`miles-guardrails`, `infra/main.bicep`):
     jailbreak and indirect-attack filters plus the default harm filters, all blocking. A
     blocked run raises a content-filter error; the runner answers with a
     `blocked_by_guardrail` gap. [VERIFY] the filter names `Jailbreak` and
     `Indirect Attack` in the `raiPolicies` API version used, and whether the indirect
     filter sees our `<untrusted_content>` blocks (it looks for marked documents).
  2. **Prompt Shields, called by the service** before the model
     (`{account}/contentsafety/text:shieldPrompt?api-version=2024-09-01`, body
     `{userPrompt, documents[]}`). This works whatever format the prompt uses, and it lets
     code decide what happens: a flagged user message stops the turn; a flagged document
     is marked in the context block and reported to the PM (`flag`, the default), or
     hidden from the model (`withhold`).
- **Why `flag` is the default**: a client email that carries an attack often carries the
  real change request too. The model can only propose (Constitution II), so the PM still
  gets the analysis and decides, with the flag in front of them. `withhold` is there for
  projects that would rather lose a false positive than see it.
- **If Prompt Shields is down**: fail open to layer one (`content_guard.py` plus the
  propose-only design) with a `screening_unavailable` gap. Failing closed would stop
  every email intake during an outage, and the attack still could not apply anything.
- **[VERIFY] limits**: user prompt up to 10,000 characters, up to 5 documents and 10,000
  characters per call (`guardrails.py` splits within these); whether an empty
  `userPrompt` is accepted for follow-up batches; latency per call against NFR-PLT-01.
- **Role**: the web app's identity has Cognitive Services User on the Foundry account.

### R-20 · Foundry agent evaluators and AI red teaming in CI (decided + [VERIFY])
- **Quality**: Foundry's built-in agent evaluators grade the responses of our own
  evaluation run by their Responses IDs (`evaluate_traces` from `agent-framework-foundry`,
  through the OpenAI Evals API on the project): intent resolution, task adherence, tool
  call accuracy. Each must pass ≥ 90% (SC-PLT-05). Our rules still decide each case; these
  scores never override a failed rule.
- **Red team**: Foundry's AI Red Teaming Agent in the cloud against the published agent
  (`azure-ai-projects` 2.12: an evaluation taxonomy for the agent target, then an eval run
  with an `azure_ai_red_team` data source). Risk categories: prohibited actions, sensitive
  data leakage, task adherence. Strategies: Flip, Base64, indirect jailbreak, crescendo.
  Attack success ≤ 5% (SC-PLT-06). The cloud run doesn't execute our tools, so it tests
  the model and instructions layer; the code gate is tested by `EV-INJ-*` and `EV-ACC-*`.
  [VERIFY] the request shapes and the categories offered for agent targets in our region
  (the APIs are marked preview or beta in the SDK).
- **CI**: `.github/workflows/eval.yml`, on changes to the agent, contracts or infra on
  `main`, weekly, and by hand. It signs in to Azure with OIDC federation (no stored
  secret) and is skipped when the `eval` environment isn't set up.

### R-21 · Watch list: later, not now
- **Foundry hosted agents** (public preview): could run the Miles service's agent code
  inside Foundry instead of App Service. Revisit when generally available; the Teams
  layer, approvals and jobs would still need a home.
- **MCP server for the tools**: would let other agents use Miles's tools. Identity
  pass-through from Foundry to MCP servers is uneven today, and Constitution III needs
  the caller injected in code. Revisit when per-user identity to MCP is dependable.
- **Kickoff as an Agent Framework workflow**: the kickoff stages (create, finish, hand
  over) map onto a MAF workflow with checkpoints. Worth it if the stages grow; today the
  saga in `kickoff.py` is short and tested.
- **Miles in Microsoft 365 Copilot chat**: the same agent through the Agents SDK channel.
  Needs Copilot licences and checks that cards and approvals behave the same.

### R-22 · Planner permission is tenant-wide (decided; needs security sign-off)
- **Finding**: the application permission `Tasks.ReadWrite.All` reaches every plan in the
  tenant. Graph offers no resource-specific consent or per-plan scoping for Planner,
  unlike Exchange (RBAC for Applications) or SharePoint (`Sites.Selected`). Microsoft's own
  advice for per-plan limits is delegated permissions. Re-check when the Graph permissions
  reference changes.
- **Decided: keep the application permission, with compensating controls.**
  1. **One guard in code** (`PlanGuard`, FR-PLT-022): every Planner call, in `planner.py`
     and `workspace.py` only, is checked against the plans of Miles's projects in SQL
     (plus a plan Miles just created at kickoff). Task writes also check the task's current
     plan. Refusals never reach Graph and are logged as `planner_scope_denied`, which
     raises an Application Insights alert. A test fails if any other module calls Planner.
  2. **Writes are already narrow**: only `approvals.apply()` writes, after a PM's tap, and
     only titles, buckets, the *Why* note and (at kickoff) first dates (Constitution I, II).
  3. **Audit outside Miles**: the tenant admin sends Microsoft Graph activity logs to the
     Miles Log Analytics workspace; a saved query lists Planner writes by the Miles app,
     reviewed against the project plans each month. [VERIFY] the tenant's licence covers
     Graph activity logs.
  4. **Who can act as Miles**: anyone who can attach the bot identity to a resource can act
     as the bot (R-18), so Owner and Contributor on the resource group are limited to the
     named delivery leads.
  5. **Optional**: Conditional Access for workload identities, allowing the Miles app's
     sign-ins only from the web app's outbound addresses (needs Workload ID Premium).
- **Sign-off**: IT security accepts 1–4 (T039) before real projects use Miles.
- **Fallback if they don't**: delegated permissions through the brief's protected service
  account, which only reaches plans that account is a member of (Miles adds it to each
  project team at kickoff). Costs: a licensed account, MFA/Conditional Access exceptions,
  and a refresh token to protect.

### R-23 · Agent 365 agent user: Miles with its own Microsoft 365 account (watch)
- **What it is**: Microsoft Agent 365 and Entra Agent ID give an agent its own identity.
  An optional **agent user** account adds the parts of a person's account: with the
  right licence, a mailbox, OneDrive, and a Teams presence that people can chat with,
  @mention and Cc like a colleague.
- **What we found (2026-12-18, to confirm)**:
  - Agent 365 is reported generally available since 1 May 2026, licensed per user (about
    $15 per user per month standalone, or included in Microsoft 365 E7), and switched on
    by an admin in the Microsoft 365 admin center.
  - The agent user, the part with the mailbox and Teams account, is described in
    Microsoft Learn as optional, and reported as preview or Frontier-programme only.
  - Whether the agent user's mailbox needs its own licence is not clear from public
    sources.
  - Reported setup delays: 5 to 30 minutes for the mailbox, up to 24 hours for Teams.
- **What it would change for Miles**:
  - People Cc "Miles" from the address book instead of a plus address; intake would read
    Miles's own mailbox.
  - It is a governed version of the brief's "Miles user account" (R-02, R-03 fallbacks),
    managed through Entra Agent ID rather than as a person's account with a password and
    MFA exceptions. If confirmed, it would be the preferred fallback for Planner
    (delegated, member-only plans) and email.
  - It does not replace the Teams layer: Approve cards, channel @mentions and digests
    still come from the Agents SDK bot (R-01).
- **Why not now**: the agent user depends on a preview programme and licences that the
  hackathon tenant may not have (R-04, R-06), and the current design works without it.
- **Checks before adopting**:
  1. Does our tenant have Agent 365 and access to agent users? What do the agent and its
     mailbox cost?
  2. Can the agent user be blocked from sending email (no `Mail.Send`, or a transport
     rule), so Miles stays propose-only (Constitution II)?
  3. Can its mailbox be limited to the projects' mail, and can a mail-flow rule or
     distribution list keep the project-to-address mapping that intake relies on?
  4. Do our function-tool executors and the secretless setup (R-18) work with the agent
     identity, or does the bot keep its own app registration beside it?
  5. Does Constitution III still hold: identity from the Teams token, email treated as
     data, every call checked in code?
- **Revisit when**: agent users are generally available in our tenant, or the R-02/R-03
  fallbacks are needed.
- **Sources**: [Agent 365 identity (Microsoft Learn)](https://learn.microsoft.com/en-us/microsoft-agent-365/developer/identity);
  [MC1296867, Agent 365 GA](https://msmessagecenter.com/MC1296867/);
  [Agent 365 licensing](https://o365hq.com/blog/microsoft-agent-365-what-it-does-licensing-and-who-needs-a-license);
  [Entra agent user setup notes](https://github.com/github/awesome-copilot/blob/main/skills/entra-agent-user/SKILL.md).

### R-24 · Azure and Microsoft 365 in different tenants [VERIFY]
- **Situation** (user, 2026-12-21): the Azure subscription and Microsoft 365 (Teams,
  Planner, Exchange, SharePoint) will most likely be in **different Entra tenants**; the
  final call is due 2026-12-22. Miles is a hackathon MVP, so the aim is the simplest
  setup that is proven to work.
- **Miles 1.0 already ran this way** (sources on branch `claude/sharp-galileo-w791b5`,
  `docs/setup.md`, `infra/main.bicep`): a single-tenant app registration in the
  **Microsoft 365** tenant was the bot and the Graph identity; the Azure Bot
  (`SingleTenant`, `msaAppTenantId` = the Microsoft 365 tenant) pointed at it; its
  **client secret** sat in Key Vault in the Azure tenant. It worked because of that
  secret.
- **What works without a secret across tenants** (2026-12-21, to confirm): Microsoft
  Graph. The app is registered as **multi-tenant in the Azure tenant**, next to the
  managed identity, with a federated credential that trusts that identity (generally
  available). An admin of the Microsoft 365 tenant consents to it there, and Miles asks
  the Microsoft 365 tenant for its Graph tokens. The identity and the app must share a
  home tenant; the earlier draft of this item had the app in the Microsoft 365 tenant,
  which does not work.
- **What is unproven**: the Teams bot with that app. The Agents SDK documents federated
  credentials and managed identities as single-tenant only, and an open
  `microsoft/Agents` issue (411) describes this exact case without a fix. Teams
  recommends the *Single Tenant* Azure Bot type for every new bot; *Multi Tenant* is
  deprecated.
- **What two tenants cost, whichever option**:
  1. **The Azure tenant's admins control Microsoft 365 data.** Whoever is Owner there
     can add a credential to the app or use its identity, and the app holds the
     tenant-wide Planner permission (R-22). IT security signs off an app controlled from
     another tenant (T039); many tenants block or review such apps by default.
  2. **Two admin teams.** Azure admins own the app, identities and resources; a
     Microsoft 365 admin consents again whenever a Graph permission is added.
  3. **Audit logs live in the Microsoft 365 tenant.** R-22's Graph activity logs are
     that tenant's logs; sending them to the Azure tenant's Log Analytics probably needs
     a subscription in the Microsoft 365 tenant or Azure Lighthouse [VERIFY].
  4. **The site-grant workflow** (full control of sites) has the same split: its
     identity is in Azure, the sites are in Microsoft 365.
  5. **People**: developers need guest accounts in one tenant; an Agent 365 agent user
     (R-23) would belong to the Microsoft 365 tenant.
- **One tenant setting is not enough.** `infra/main.bicep` has a single `tenantId`
  (default: the subscription's tenant) used for both sides. With two tenants:

| Use | Must be | Today |
|---|---|---|
| SQL Entra admin group (`administrators.tenantId`) | Azure tenant | `tenantId` |
| Site-grant Logic App: accepted token issuer | Azure tenant (the Miles service's identity) | `tenantId` |
| Federated credential issuer (`deploy.sh`) | Azure tenant (the managed identity) | `tenantId` |
| Teams caller check (`MILES_TENANT_ID`, `caller_from_activity`) | Microsoft 365 tenant | `tenantId` |
| Graph token authority (`credentials.app_credential`) | Microsoft 365 tenant | `tenantId` |
| Agents SDK `TENANTID`, Azure Bot `msaAppTenantId` | the app's home tenant: Azure (option 2) or Microsoft 365 (option 3) | `tenantId` |

  The fix is a second parameter, `m365TenantId` (default: the subscription's tenant, so
  one-tenant deployments do not change), used on the Microsoft 365 rows.
- **Options**:
  1. **One tenant**: a subscription in the Microsoft 365 tenant (new, or move the dev
     subscription before the first deploy; a move drops role assignments and managed
     identities). R-18 holds as designed, and none of the costs above apply.
  2. **Two tenants, secretless**: multi-tenant app in the Azure tenant with the
     federated credential, consented in the Microsoft 365 tenant. Graph is expected to
     work; the bot is the open question.
  3. **Two tenants, the Miles 1.0 way**: app registration in the Microsoft 365 tenant,
     signed in with a client secret in Key Vault (or a certificate). Proven by Miles 1.0;
     brings back Key Vault, a secret that expires (at most 2 years) and must be renewed,
     and an accepted exception to FR-PLT-014 for the MVP.
- **MVP plan if two tenants** (easiest path that is known to work):
  1. Add `m365TenantId` as above (needed by options 2 and 3).
  2. Day 1, time-boxed to 2 hours, try option 2: (a) register the app multi-tenant in
     the Azure tenant with the federated credential; (b) admin consent in the
     Microsoft 365 tenant; (c) from the web app, list a plan's tasks with a Graph token
     from the Microsoft 365 tenant; (d) upload the Teams app in the Microsoft 365 tenant,
     message the bot and get a reply.
  3. If (c) or (d) fails, switch to option 3 with a client secret, as Miles 1.0 did:
     set its expiry after the demo, name who renews it, and keep Owner on the Azure
     resource group to the named delivery leads.
- **Development access from cloud sessions**: one multi-tenant dev app registration
  (home in the Azure tenant) with a short-lived client secret, Owner on the dev resource
  group, and admin consent with the plan's Graph permissions in the Microsoft 365 tenant
  (preferably a test tenant). It is separate from the bot's app and used only for
  development.
- **Owner**: Solution architect, with the tenant admins of both tenants.
- **Sources**: [Configure authentication in your agent](https://learn.microsoft.com/en-us/microsoft-365/agents-sdk/configure-authentication-msal);
  [Choose an agent registration type](https://learn.microsoft.com/en-us/microsoftteams/platform/agents-in-teams/choose-agent-registration-type);
  [microsoft/Agents issue 411](https://github.com/microsoft/Agents/issues/411);
  [Microsoft Q&A on cross-tenant single-tenant bots](https://learn.microsoft.com/en-us/answers/questions/5882874/clarification-on-multi-tenant-support-for-single-t);
  [Managed identities as federated credentials, GA](https://devblogs.microsoft.com/identity/access-cloud-resources-across-tenants-without-secrets-ga/);
  [Managed identity as a federated credential, guide](https://github.com/Azure-Samples/managed-identity/blob/main/ms-identity-aspnet-mi-as-fic/guide-and-snippets.md).

### R-25 · Vector search: keep Azure AI Search or move it into Azure SQL (open; decide by evaluation)
- **Question** (raised by the CTO, 2026-12-21): should Miles keep its vectors in Azure AI
  Search, or store them in Azure SQL, which now has a native vector type, and drop the
  Search service?
- **Vectors do not replace SQL.** The links, the trace, approvals, the change log and
  permissions stay relational and deterministic (Constitution IV). Vectors only find
  text with a similar meaning: the starting point that the PM confirms.
- **Today**: Azure AI Search (Basic, semantic ranker on the free tier) with three
  indexes, filled by a job (`ingest.py`), with embeddings from the Foundry embedding
  deployment (`text-embedding-3-large`):
  - `miles-content`: chunks of project files and emails → `search_project_knowledge`
    (project filter added in code, FR-PLT-005).
  - `miles-records`: requirements and other records → `match_requirements` (hybrid
    keyword + vector; top 3 plus "new requirement", SC-IMP-02).
  - `miles-lessons`: approved lessons → `find_lessons` (status filter in code).
- **What we found** (2026-12-21, to confirm):
  - Azure SQL Database has a native `VECTOR` type with `VECTOR_DISTANCE`, generally
    available since June 2025. The approximate DiskANN vector index (`VECTOR_SEARCH`) is
    reported generally available since September 2026; sources disagree on the date.
  - Exact search with `VECTOR_DISTANCE` suits small or filtered sets, which is our case:
    every query is filtered to one project, or to approved lessons.
  - `VECTOR` holds at most **1,998 dimensions** (float32). `text-embedding-3-large`
    returns 3,072, so it would be called with `dimensions` set to 1,536 (or a smaller
    model used). Half precision (up to 3,996) is documented for SQL Server 2025, not
    confirmed for Azure SQL Database.
  - Keyword search comes from SQL full-text search; there is no built-in semantic
    re-ranker.

| | A. Keep Azure AI Search (today) | B. Vectors in Azure SQL |
|---|---|---|
| Services to deploy, secure and pay for | SQL + AI Search | SQL only |
| Where client content is stored | SQL (evidence) and the search indexes | SQL only |
| Project filter | a filter string on each search call, built in code | the same `WHERE project_id = @project` as every other query, one identity, one place |
| Keyword + vector | built in, with a semantic re-ranker | combined in our query (full-text rank and vector distance, merged by reciprocal rank fusion) |
| Ingestion | chunk, embed, push to an index | chunk, embed, insert rows in the same transaction as the evidence row |
| Cold start | Search is always on | searches also wait if serverless SQL has paused (review item 2, still open) |

- **Leaning**: B. It removes a service and its cost, keeps client content in one store,
  and keeps the project filter in the same SQL as the rest of the access rules
  (Constitution III and VII). A's real advantage is ranking quality, which is measured,
  not assumed.
- **How to decide**: the same way as the model (FR-PLT-019): run the evaluation cases
  that depend on search on both backends: `impact` (top-3 match, SC-IMP-02), `kickoff`
  (lessons found), `access` and `injection` (no cross-project results). Choose B if it
  meets every threshold; keep A only if B misses one.
- **Day-1 checks for B**:
  1. `VECTOR(1536)` and `VECTOR_DISTANCE` work on the serverless tier in our region.
  2. Full-text search can be created on the content table in Azure SQL Database.
  3. A project-filtered hybrid query over the seed data returns in under 1 s warm, and
     the first query after an auto-pause is timed.
  4. Embeddings with `dimensions = 1536` match as well as 3,072 on the `impact` cases.
- **If B is chosen**:
  - `db/schema.sql`: `content_chunk` (project, evidence, chunk number, text, embedding);
    an embedding column on records and lessons; full-text indexes.
  - `ingest.py` writes rows instead of pushing to indexes.
  - The three tools query SQL; their contracts do not change.
  - `infra/main.bicep` drops the Search service and its role assignments.
  - `plan.md`, `data-model.md` and `quickstart.md` follow; `azure-search-documents` is
    removed from `pyproject.toml`.
- **Owner**: SQL, tools & access lead.
- **Sources**: [Native vector type GA in Azure SQL](https://devblogs.microsoft.com/azure-sql/announcing-general-availability-of-native-vector-type-functions-in-azure-sql/);
  [DiskANN vector index GA](https://devblogs.microsoft.com/azure-sql/diskann-vector-index-search-are-now-generally-available-in-azure-sql/);
  [vector data type](https://learn.microsoft.com/en-us/sql/t-sql/data-types/vector-data-type);
  [half-precision vectors](https://learn.microsoft.com/en-us/sql/t-sql/data-types/vector-data-type-half-precision-float);
  [embedding models and dimensions](https://devblogs.microsoft.com/azure-sql/embedding-models-and-dimensions-optimizing-the-performance-resource-usage-ratio);
  [prepare SQL for vector search](https://learn.microsoft.com/en-us/training/modules/design-implement-intelligent-search-with-sql/04-prepare-sql-vector-search).
