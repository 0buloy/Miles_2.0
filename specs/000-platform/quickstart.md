# Quickstart: deploy Miles and run the demo

This is the path from an empty subscription to the Phoenix/Unicorn demo. Miles uses
**two tenants** (decided 2026-12-26, R-24):

- the **Azure tenant**: the subscription, Miles's resources and managed identities, and
  its two app registrations;
- the **Microsoft 365 tenant**: Teams, Planner, Exchange, SharePoint and the people.

One tenant also works: use the same ID for both. Steps marked **(Microsoft 365)** need an
admin of the Microsoft 365 tenant; everything else is done from the Azure tenant.

## 0. Prerequisites

- In the Azure tenant: Owner (or Contributor + User Access Administrator) on one resource
  group, permission to create app registrations (the default for users, or the
  *Application Developer* role), and the Azure CLI (`az`), Bicep (`az bicep install`) and
  Python 3.12 or later.
- In the Microsoft 365 tenant: a Global Administrator or Privileged Role Administrator
  for one consent click per app, an Exchange admin for the intake mailbox, and a Teams admin
  for the app upload. The last two need PowerShell 7 and, once,
  `Install-PSResource ExchangeOnlineManagement, MicrosoftTeams`.
- Answers to R-04 (region, models) in `research.md`.
- The scripts' packages, once, from the repository folder: `python -m venv .venv`, activate
  it (`source .venv/bin/activate`; in Git Bash `source .venv/Scripts/activate`), then
  `pip install -e .`.

On Windows, run the commands in **Git Bash** (it comes with Git for Windows). If `az` isn't
found right after you install it, open a new terminal.

## 1. Fill in the parameters

Copy `infra/main.parameters.example.json` to `infra/main.parameters.json` and fill it in:
subscription, region, name prefix, **`m365TenantId`** (the Microsoft 365 tenant's ID),
chat and embedding model names, and the intake mailbox address. Leave `botAppId` and
`siteGrantAppId` empty: the deploy creates both apps and fills them in. The SQL admin
group (`sqlAdminGroupObjectId`) is a group in the **Azure** tenant; add yourself to it, for
§4. The PM group
(`pmGroupId`, §3.4) is a group in the **Microsoft 365** tenant. **Nothing
environment-specific goes anywhere else** (FR-PLT-017).

The chat model is the one `eval/choose_model.py` picked (§7, R-04). On a first deploy,
before any evaluation has run, use the newest chat model your subscription has quota for
and run the model choice once the demo data is in.

**Check the region before you deploy.** A subscription can't always use every region or
model. One with Visual Studio credits, for example, has no quota for the newest models and
can't raise it, and busy regions may refuse it Azure SQL or App Service (R-04). The first
command lists the models you have quota for (in thousands of tokens a minute; the template
asks for 50 each), the second says whether Azure SQL is allowed, and the third is your
limit for B1 web app plans (0 means pick another region):

```bash
az cognitiveservices usage list --location <region> --query "[?limit > to_number('0')].{model:name.value, limit:limit}" --output table
```

```bash
az rest --url "https://management.azure.com/subscriptions/<subscription ID>/providers/Microsoft.Sql/locations/<region>/capabilities?api-version=2021-11-01" --query "reason || 'Azure SQL is allowed here'"
```

```bash
az rest --url "https://management.azure.com/subscriptions/<subscription ID>/providers/Microsoft.Web/locations/<region>/providers/Microsoft.Quota/quotas?api-version=2023-02-01" --query "value[?name=='B1'].properties.limit.value | [0]"
```

The region must also offer
[Foundry Agent Service](https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions)
and [semantic ranker](https://learn.microsoft.com/azure/search/search-region-support).

## 2. Deploy (one run)

```bash
az login --tenant <Azure tenant ID>
```

```bash
./infra/deploy.sh infra/main.parameters.json
```

One run does all of this, and running it again is safe:

1. **App registrations** (`scripts/setup_apps.py`), in the Azure tenant: *Miles* (the
   Teams bot and its Graph identity) and *Miles site grant* (the only identity that can
   grant SharePoint sites). Both are multi-tenant when Microsoft 365 is another tenant,
   have no client secret, and ask for exactly the Graph permissions in `plan.md`. Their
   IDs are saved to the parameters file.
2. **Azure resources**: Foundry account + project + model deployments (with the
   `miles-guardrails` policy), App Service plan, the Miles web app and the small
   site-grant web app (managed identities), Azure SQL (Entra-only), Azure AI Search, a
   storage account for the bot's conversation state (no keys), Application Insights, the
   Bot Service registration with its Teams channel, and one small scheduler Logic App per
   job (each only calls `POST /api/jobs/{name}`). There is no Key Vault: Miles stores no
   secret (FR-PLT-014).
3. **Federated credentials**: each app trusts its managed identity, so Teams, Graph and
   the site grant work without a secret (R-18); it warns if an app has a secret.
4. **The code**, to both web apps. App Service installs the Python packages itself, about
   3 minutes per app on B1, and the script waits until each app has started. The first
   deploy can take longer. `https://<app>.azurewebsites.net/healthz` shows which version runs.
5. **What to do next**, printed at the end: two consent links, the Exchange command and the
   Teams app commands for §3.1, §3.2 and §3.5, with Miles's app ID and your mailbox filled
   in, then the database and agent commands for §4 and §5 with your server, web app and
   project filled in.

## 3. Microsoft 365 setup (Microsoft 365)

1. **Consent.** A Global Administrator or Privileged Role Administrator of the Microsoft
   365 tenant opens the two links the deploy printed and accepts each; the page then
   says "Done". This adds *Miles* and *Miles site grant* to that tenant's *Enterprise
   applications* with exactly the permissions in `plan.md`. Open the links again
   whenever that list changes (for example after §3.6). If the organisation won't
   consent to *Miles site grant* (it can grant any site), skip that link: Miles then asks
   for each new team's site to be granted by hand (it tells the PM after 24 hours).
   `Tasks.ReadWrite.All` reaches every plan in the tenant; Miles limits itself in code,
   and IT security signs off on that (R-22, T039).
2. **Intake mailbox** (Exchange admin): create the shared mailbox `miles-intake@` with
   plus addressing on, and the mail-flow rule for older projects' group addresses (R-03).
   Then run the `scripts/setup_mailbox.ps1` command the deploy printed, with the *Object ID*
   of *Miles* from *Enterprise applications* in the Microsoft 365 tenant (not from *App
   registrations*). It limits Miles to that one mailbox with **Exchange RBAC for
   Applications**, and checks that Miles can't reach another. If the tenant never had
   custom Exchange settings, the script turns them on first. Exchange can then refuse the
   permission for a while, so the script tries again every 2 minutes, for up to an hour.
   Miles can use the mailbox within 2 hours. **Don't** grant the Graph permission
   `Mail.ReadWrite` in Entra: that would open every mailbox.
3. **Sites.Selected**: nothing to do. Each project team's site is granted to Miles by the
   site-grant service when the team is created (R-10).
4. **PM group and team policies.** Create a security group (in the Microsoft 365 tenant)
   of the people who may start projects and put its ID in `pmGroupId`; re-run
   `deploy.sh`. Miles creates one private team per project at kickoff (`002`). Check the
   tenant's group naming policy, creation restrictions and expiry policy with the admin
   (R-17); the team alias prefix is `teamAliasPrefix` (`proj-`).
5. **Teams app** (Teams admin): run the two commands the deploy printed.
   `scripts/build_app_package.py` builds the package, and `scripts/upload_teams_app.ps1`
   adds it to the tenant's own Teams apps (R-05) and prints a link. Whoever wants to use
   Miles opens the link and clicks *Add*. If Teams refuses the package, the script shows
   why and waits for a corrected one, so you sign in once. Teams can take a few hours to
   show a new app to everyone. Say *hi* to Miles: it answers whether Teams, Azure and Microsoft 365 work
   together (R-24). After a change to the manifest, raise its `version` and run both again.
   Allow the app in the Teams admin centre so Miles can install it in each new project team
   with its RSC permission. For the demo, Phoenix's team and plan are created by `seed.py`;
   Unicorn is created live by the kickoff.
6. **Private channels (optional).** Leave `allowPrivateChannels` false until the private
   channel checks in R-17 pass. Then set it to true, re-run `deploy.sh` (it adds one
   permission to *Miles*) and open the *Miles* consent link again; the kickoff form then
   offers a private project channel.
7. **Planner audit (optional for the demo).** Ask the Microsoft 365 admin to turn on
   **Microsoft Graph activity logs** and send them to a Log Analytics workspace, so
   Planner writes by Miles can be audited outside Miles (R-22). With two tenants, the
   Miles workspace is in the other tenant: that needs someone with access to both, or
   Azure Lighthouse [VERIFY], else a workspace in the Microsoft 365 tenant. Miles's own
   change log records every Planner write either way. Keep Owner/Contributor on the
   resource group to the named delivery leads.
8. **Evaluation in CI (optional, recommended).** Create a GitHub environment `eval` and
   an Entra app (or user-assigned identity) **in the Azure tenant** with a federated
   credential for this repository's `eval` environment, with Azure AI User on the Foundry
   project. Set the environment variables listed at the top of
   `.github/workflows/eval.yml` (`AZURE_TENANT_ID` is the Azure tenant). No secret is
   stored in GitHub (R-20).

**Local development** (dev tunnel): a laptop has no managed identity, so use a separate
dev app registration with a client secret in a local `.env` only. Register it in the
**Microsoft 365** tenant (single tenant), so it needs no cross-tenant consent, and set both
`MILES_M365_TENANT_ID` and the Agents SDK `...__TENANTID` to that tenant, with
`CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE=ClientSecret`, `...__CLIENTSECRET` and
`MILES_DEV_CLIENT_SECRET`. The service refuses `MILES_DEV_CLIENT_SECRET` in App Service.

## 4. Database and data

Signed in to the Azure tenant (`az login`) as a member of the SQL admin group; the deploy
prints these lines with your values filled in:

```bash
export MILES_SQL_SERVER=<sqlServerFqdn> MILES_SQL_DATABASE=miles MILES_RESOURCE_GROUP=<resource group>
```

```bash
python scripts/db_apply.py db/schema.sql          # creates tables, view, indexes
python scripts/db_apply.py --grant <webAppName>   # the web app's identity: db_datareader + db_datawriter
python scripts/seed.py db/seed/                   # Phoenix, Unicorn, roles, lessons, links (T023)
```

At first the database's firewall lets in only Azure. If it refuses your computer,
`db_apply.py` prints the `az sql server firewall-rule create` command for your computer's
address: run it, wait a few minutes, and run the script again. When you're done, remove the
rule (`az sql server firewall-rule delete … --name deploy-computer`, also printed). Grant
`EXECUTE` too if the queries move into stored procedures.

## 5. Publish the agent to Foundry

```bash
export FOUNDRY_PROJECT_ENDPOINT=<foundryProjectEndpoint> FOUNDRY_CHAT_DEPLOYMENT=<chatDeploymentName>
```

```bash
python scripts/publish_agent.py          # agent/agent.yaml + agent/instructions.md + contracts/tools/*.json
FOUNDRY_FAST_DEPLOYMENT=<fastDeploymentName> python scripts/publish_agent.py --fast   # only if fastModelName is set
```

The deploy gave the person who ran it the *Azure AI User* role on the Foundry resource,
which publishing needs. Anyone else who publishes needs it too: being Owner of the
subscription isn't enough. A new role can take a few minutes to work.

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

Use this when the organisers' subscription or tenant differs from ours. Target: under 1
hour for a subscription move (SC-PLT-04). Re-running `deploy.sh` does most of it.

### New subscription in the same Azure tenant

- [ ] Update `infra/main.parameters.json` (subscription, region, models; keep `botAppId`
      and `siteGrantAppId`) and run `deploy.sh`. It points both apps' federated
      credentials at the new managed identities, which stops the old environment's bot
      and site grant. If it says the bot's app ID is already used by another bot,
      delete the old resource group's Bot Service first.
- [ ] Check model quota in the new region (R-04).
- [ ] Re-grant the **new** web app identity its SQL roles (Search, Foundry and Prompt
      Shields roles are in `main.bicep`).
- [ ] Re-run `db_apply.py`, `seed.py` (or restore a `.bacpac`), the ingestion job and
      `publish_agent.py`.
- [ ] Run the smoke test and `eval/run_eval.py --set access`.

Unchanged: Graph consent, `Sites.Selected` grants, the mailbox scope, the Teams app, groups.

### New Azure tenant (Microsoft 365 stays)

Everything above, plus:
- [ ] Empty `botAppId` and `siteGrantAppId` and run `deploy.sh` from the new Azure
      tenant (`az login --tenant`): it creates both apps there.
- [ ] In the Microsoft 365 tenant: open the two new consent links, redo §3.2's Exchange
      commands for the new Miles app, upload the Teams app again with the new bot ID
      (§3.5), and remove the old *Miles* apps from *Enterprise applications*.
- [ ] Recreate the SQL admin group in the new Azure tenant (`sqlAdminGroupObjectId`).

### New Microsoft 365 tenant

- [ ] Set `m365TenantId` and run `deploy.sh` (it makes the apps multi-tenant if needed).
- [ ] All of §3 in the new tenant: consent, intake mailbox and its RBAC scope, PM group,
      Teams app.
- [ ] Recreate the Phoenix and Unicorn groups, Teams, plans and sites, and update
      `project` rows (group ID, plan ID, intake address).
- [ ] Re-map `project_role` to the new users' object IDs (`seed.py
      --roles roles.<tenant>.json`).
