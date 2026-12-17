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

## 2. Deploy Azure resources

```bash
./infra/deploy.sh infra/main.parameters.json
```

This creates the resource group with: Foundry account + project + model deployments, App
Service plan + web app (managed identity), Azure SQL (Entra-only), Azure AI Search, Key
Vault, Application Insights, and the scheduler identity. Run it a **second time** after
step 3.1 with `botAppId` set: that adds the Bot Service registration, its Teams channel and
one small scheduler Logic App per job (each only calls `POST /api/jobs/{name}`). With
`deliveryTeamId` set it also adds the **site-grant** Logic App (§3.7).

## 3. Tenant setup (tenant)

1. **App registration** for the bot (single-tenant). Store its secret in Key Vault as
   `bot-client-secret`, set the Application ID URI to `api://<app id>` (the scheduler's
   token audience), put the app ID in `botAppId`, and re-run `deploy.sh`.
2. **Graph application permissions** from `plan.md`, with admin consent.
3. **Sites.Selected** `write` grant on the delivery team's site (R-10). That covers the
   *Kickoff* folder and any standard project channel. Private project channels (the
   default) each have their own site: see §3.7.
4. **Intake mailbox** `miles-intake@`, the mail-flow rule, and the RBAC for Applications
   scope (R-03).
5. **Delivery team and PM group.** Create one Team for delivery projects (for example
   *Delivery Projects*) with a *Kickoff* folder in its General files, and an Entra
   security group of the people who may start projects. Put their IDs in `deliveryTeamId`
   and `pmGroupId` and re-run `deploy.sh`. Miles creates each project's channel, plan and
   folders in this team at kickoff (`002`, R-17).
6. **Teams app**: zip `appPackage/` and upload it (R-05); install it in the delivery team
   and consent to the RSC permission. For the demo, Phoenix's channel and plan are created
   by `seed.py`; Unicorn is created live by the kickoff.
7. **Private project channels.** Give the site-grant workflow's managed identity
   (`siteGrantPrincipalId` output of `deploy.sh`) the Graph application permissions
   `Sites.FullControl.All` and `Channel.ReadBasic.All`, with admin consent. It is the only
   identity that holds them; it grants Miles `write` on one private channel's site at a
   time (002 plan, CHK-25). If your organisation does not allow this, either grant each
   new channel's site to Miles by hand when Miles asks (it tells the PM after 24 hours), or
   set the app setting `MILES_DEFAULT_CHANNEL_TYPE=standard` so the form defaults to
   standard channels. Check with the tenant admin that apps can
   be added to private channels (Teams admin centre; R-17).

## 4. Database and data

```bash
python scripts/db_apply.py db/schema.sql          # creates tables, view, indexes
python scripts/seed.py db/seed/                   # Phoenix, Unicorn, roles, lessons, links
```

Grant the web app's managed identity `db_datareader` + `db_datawriter`, plus `EXECUTE` if
the queries are moved into stored procedures.

## 5. Publish the agent to Foundry

```bash
python scripts/publish_agent.py      # agent/agent.yaml + agent/instructions.md + contracts/tools/*.json
```

Each run creates a new **agent version**. The version number is logged and recorded in
the evaluation report.

## 6. Smoke test (CHK-07 and R-01)

1. In Teams, 1:1 with Miles as the Phoenix PM: *"What does REQ-004 require?"*. You get an
   answer card with sources.
2. As a Unicorn-only member: *"What's in Phoenix?"*. You get no access.
3. Send a test mail to `phoenix@`. Within 2 minutes the PM gets a match card.
4. As the Phoenix PM, opt in to change alerts, then in Planner move TSK-002's due date
   to 15 Jan. Within 20 minutes (working hours) you get a "Planner changes" card saying
   MS-02 went from Green to Red (`008`, CHK-22).
5. Optional R-01 check: publish the bare agent from the Foundry portal to Teams for the
   team only, and ask a read-only question.

## 7. Evaluate

```bash
python eval/run_eval.py --all          # writes eval/reports/<date>.md
python scripts/check_traceability.py   # every FR has a check; every check exists
```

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
- [ ] Re-grant the **new** managed identity: SQL roles, Key Vault secrets user, Search
      index contributor, Foundry project user.
- [ ] Point the existing bot app registration at the new web app's endpoint (Bot Service
      messaging endpoint).
- [ ] Re-run `db_apply.py`, `seed.py` (or restore a `.bacpac`), the ingestion job and
      `publish_agent.py`.
- [ ] Run the smoke test and `eval/run_eval.py --set access`.

Unchanged: app registration, Graph consent, `Sites.Selected` grants, mailbox scope, Teams
app, groups.

### New tenant

Everything in the list above, plus:
- [ ] New bot app registration, Graph consent and Key Vault secret.
- [ ] Recreate the Phoenix and Unicorn groups, Teams, plans and sites, and update
      `project` rows (group ID, plan ID, intake address).
- [ ] Intake mailbox, mail-flow rule and RBAC for Applications scope.
- [ ] `Sites.Selected` grants.
- [ ] Upload the Teams app (new bot ID in `appPackage/manifest.json` through the
      parameters) and get admin approval.
- [ ] Re-map `project_role` to the new users' object IDs (`seed.py
      --roles roles.<tenant>.json`).
