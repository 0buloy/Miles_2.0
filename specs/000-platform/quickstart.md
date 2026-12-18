# Quickstart: deploy Miles and run the demo

This is the path from an empty subscription to the Phoenix/Unicorn demo. Steps marked
**(tenant)** need a Microsoft 365 / Entra admin; everything else is in the Azure
subscription.

## 0. Prerequisites

- An Azure subscription with Owner (or Contributor + User Access Administrator) on one
  resource group, and the Azure CLI (`az`), Bicep and Python 3.12.
- Microsoft 365 tenant admin help for the **(tenant)** steps.
- Answers to R-04 (region, models) and R-06 (which tenant) in `research.md`.

## 1. Fill in the parameters

Copy `infra/main.parameters.example.json` to `infra/main.parameters.json` and fill it in:
subscription, region, name prefix, tenant ID, chat and embedding model names, and the
intake mailbox address. **Nothing environment-specific goes anywhere else** (FR-PLT-017).

The chat model is the one `eval/choose_model.py` picked (§7, R-04). On a first deploy,
before any evaluation has run, use the newest chat model your region offers and run the
model choice once the demo data is in.

## 2. Deploy Azure resources

```bash
./infra/deploy.sh infra/main.parameters.json
```

This creates the resource group with: Foundry account + project + model deployments (with
the `miles-guardrails` policy), App Service plan + web app (managed identities), Azure SQL
(Entra-only), Azure AI Search, a storage account for the bot's conversation state (no
keys), Application Insights, the scheduler identity and the bot identity. There is no Key Vault: Miles stores no secret (FR-PLT-014). Run it a **second time** after
step 3.1 with `botAppId` set: that adds the Bot Service registration, its Teams channel and
one small scheduler Logic App per job (each only calls `POST /api/jobs/{name}`), and the
**site-grant** Logic App (§3.7).

## 3. Tenant setup (tenant)

1. **App registration** for the bot (single-tenant), **with no client secret**. Set the
   Application ID URI to `api://<app id>` (the scheduler's token audience), put the app ID
   in `botAppId`, and re-run `deploy.sh`. The second run adds a federated identity
   credential that trusts the bot managed identity, so Teams and Graph work without a
   secret (R-18), and warns if the registration still has a secret or certificate.
2. **Graph application permissions** from `plan.md`, with admin consent. `Tasks.ReadWrite.All`
   reaches every plan in the tenant; Miles limits itself in code, and IT security signs off
   on that (R-22, T039). Ask the tenant admin to send **Microsoft Graph activity logs** to
   the Miles Log Analytics workspace, so Planner writes by Miles can be audited, and keep
   Owner/Contributor on the resource group to the named delivery leads.
3. **Sites.Selected**: nothing to grant by hand. Each project team's site is granted to
   Miles by the site-grant workflow when the team is created (§3.7, R-10).
4. **Intake mailbox** `miles-intake@` with plus addressing on, the mail-flow rule for
   older projects' group addresses, and the RBAC for Applications scope (R-03).
5. **PM group and team policies.** Create an Entra security group of the people who may
   start projects and put its ID in `pmGroupId`; re-run `deploy.sh`. Miles creates one
   private team per project at kickoff (`002`). Check the tenant's group naming policy,
   creation restrictions and expiry policy with the admin (R-17); the team alias prefix is
   `teamAliasPrefix` (`proj-`).
6. **Teams app**: zip `appPackage/` and upload it to the organisation's app catalog (R-05).
   Allow it in the Teams admin centre so Miles can install it in each new project team
   with its RSC permission. For the demo, Phoenix's team and plan are created by
   `seed.py`; Unicorn is created live by the kickoff.
7. **Site-grant workflow.** Give its managed identity (`siteGrantPrincipalId` output of
   `deploy.sh`) the Graph application permissions `Sites.FullControl.All`,
   `Group.Read.All` and `Channel.ReadBasic.All`, with admin consent. It is the only
   identity that holds them; it grants Miles `write` on a new project team's site, only
   for teams Miles owns and created less than 2 days ago (002 plan, CHK-25). If your
   organisation does not allow this, grant each new team's site to Miles by hand when
   Miles asks (it tells the PM after 24 hours).
8. **Private channels (optional).** Leave `allowPrivateChannels` false until the private
   channel checks in R-17 pass. Then set it to true and re-run `deploy.sh`; the kickoff
   form then offers a private project channel.

9. **Evaluation in CI (optional, recommended).** Create a GitHub environment `eval` and
   an Entra app (or user-assigned identity) with a federated credential for this
   repository's `eval` environment, with Azure AI User on the Foundry project. Set the
   environment variables listed at the top of `.github/workflows/eval.yml`. No secret is
   stored in GitHub (R-20).

**Local development** (dev tunnel): a laptop has no managed identity, so use a separate
dev app registration with a client secret in a local `.env` only:
`CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE=ClientSecret`, `...__CLIENTSECRET`
and `MILES_DEV_CLIENT_SECRET`. The service refuses `MILES_DEV_CLIENT_SECRET` in App Service.

## 4. Database and data

```bash
python scripts/db_apply.py db/schema.sql          # creates tables, view, indexes
python scripts/seed.py db/seed/                   # Phoenix, Unicorn, roles, lessons, links
```

Grant the web app's managed identity `db_datareader` + `db_datawriter`, plus `EXECUTE` if
the queries are moved into stored procedures.

## 5. Publish the agent to Foundry

```bash
python scripts/publish_agent.py          # agent/agent.yaml + agent/instructions.md + contracts/tools/*.json
python scripts/publish_agent.py --fast   # only if fastModelName is set: miles-fast for job turns
```

Each run creates a new **agent version**. Put the printed version in `agentVersion` and
re-run `deploy.sh --infra` so the service pins it; it is also recorded in the evaluation
report.

## 6. Smoke test (CHK-07 and R-01)

1. In Teams, 1:1 with Miles as the Phoenix PM: *"What does REQ-004 require?"*. You get an
   answer card with sources.
2. As a Unicorn-only member: *"What's in Phoenix?"*. You get no access.
3. Send a test mail to `phoenix@`. Within 2 minutes the PM gets a match card. After a
   kickoff, do the same with the new project's plus address (`miles-intake+<id>@…`, R-03).
4. As the Phoenix PM, opt in to change alerts, then in Planner move TSK-002's due date
   to 15 Jan. Within 20 minutes (working hours) you get a "Planner changes" card saying
   MS-02 went from Green to Red (`008`, CHK-22).
5. Optional R-01 check: publish the bare agent from the Foundry portal to Teams for the
   team only, and ask a read-only question.

## 7. Evaluate

```bash
python eval/run_eval.py --all --json-out eval/reports/run.json         # our cases
python eval/foundry_eval.py quality --run eval/reports/run.json        # Foundry's agent evaluators
python eval/foundry_eval.py redteam                                     # Foundry's red team
python scripts/check_traceability.py   # every FR has a check; every check exists
```

**Choosing the model** (R-04, FR-PLT-019): copy `eval/models.example.json` to
`eval/models.json`, list the candidates, run the three commands above once per candidate
deployment with `--json-out eval/reports/<name>.<run|quality|redteam>.json`, then:

```bash
python eval/choose_model.py eval/models.json
```

It names the cheapest model that meets every threshold, or keeps the current one. Put the
winner in `chatModelName` / `chatModelVersion` (and `fastModelName` for job turns), re-run
`deploy.sh`, and publish the agent again.

## 8. Demo reset

```bash
python scripts/seed.py db/seed/ --reset   # restores Phoenix/Unicorn to the demo baseline
```

The reset also deletes Planner tasks created during the demo (those with a Miles *Why*
note and `created_by_cr_id` after the baseline). Keep a backup recording of the demo.

---

## Moving to another subscription or tenant

Use this when the organisers' subscription or tenant differs from ours (R-06). Target:
under 1 hour for a subscription move (SC-PLT-04).

### Same tenant, new subscription

- [ ] Update `infra/main.parameters.json` (subscription, region, models) and run `deploy.sh`.
- [ ] Check model quota in the new region (R-04).
- [ ] Re-grant the **new** managed identity: SQL roles (Search, Foundry and Prompt Shields
      roles are in `main.bicep`). The second `deploy.sh` run points the bot's federated
      credential at the new bot identity, which stops the old environment's bot.
- [ ] Point the existing bot app registration at the new web app's endpoint (Bot Service
      messaging endpoint).
- [ ] Re-run `db_apply.py`, `seed.py` (or restore a `.bacpac`), the ingestion job and
      `publish_agent.py`.
- [ ] Run the smoke test and `eval/run_eval.py --set access`.

Unchanged: app registration, Graph consent, `Sites.Selected` grants, mailbox scope, Teams
app, groups.

### New tenant

Everything in the list above, plus:
- [ ] New bot app registration (no secret) and Graph consent; `deploy.sh` adds its
      federated credential.
- [ ] Recreate the Phoenix and Unicorn groups, Teams, plans and sites, and update
      `project` rows (group ID, plan ID, intake address).
- [ ] Intake mailbox, mail-flow rule and RBAC for Applications scope.
- [ ] `Sites.Selected` grants.
- [ ] Upload the Teams app (new bot ID in `appPackage/manifest.json` through the
      parameters) and get admin approval.
- [ ] Re-map `project_role` to the new users' object IDs (`seed.py
      --roles roles.<tenant>.json`).
