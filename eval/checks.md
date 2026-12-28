# Checks (`CHK-*`)

Checks verify requirements that a model evaluation can't: code paths, deployment,
permissions and timing. Evaluation cases (`EV-*`) are in `datasets/*.jsonl`.
`scripts/check_traceability.py` reads the IDs below, so keep the `### CHK-NN` headings.

| Type | Meaning |
|---|---|
| unit | `pytest` in `tests/`, runs in CI |
| sql | runs against the seeded database (`pytest -m sql`) |
| integration | runs against the demo tenant (`pytest -m integration`) |
| deploy | run after each deployment, by script or by hand |
| manual | a person follows the steps during the demo rehearsal |

### CHK-01
**unit** · Identity: `Caller` is built from `activity.from_property.aad_object_id` and the
tenant ID; a user ID written in the message text is ignored; another tenant is rejected,
and every Teams turn from a tenant other than the Microsoft 365 tenant stops before any
handler runs (`app.py` `before_turn`; the app is multi-tenant across two tenants, R-24). A
made-up message is refused before anything is sent (`tests/test_teams.py`): one with a
genuine Entra token from any tenant, or with a reply address that isn't Microsoft's.

### CHK-02
**unit** · Authorisation matrix: every (role × action × same/other project) combination
gives the expected allow or deny, including no role, agent admin, lessons across
projects (PM and deputy only), and starting a new project (PM group only).

### CHK-03
**unit** · Single writer: only `propose_changes.json` has `x-miles.writes = true`; no
module under `tools/` imports `approvals`; the SQL user of the read path has no write
grant (deploy step).

### CHK-04
**unit** · Approvals: wrong role, other project, expired, stale (row version changed),
double tap with the same idempotency key, concurrent approve, a failed apply rolling back,
and revert restoring `before`.

### CHK-05
**unit** + **deploy** · No secrets in Azure (`tests/test_secretless.py`): `main.bicep`
sets the Agents SDK to `FederatedCredentials` and has no client secret or Key Vault; the
service refuses a dev secret in App Service; `scripts/setup_apps.py` never creates one
(`tests/test_setup_apps.py`). With two tenants (R-24), the apps' home and the Agents SDK
tenant are the Azure tenant and Graph tokens come from the Microsoft 365 tenant. After
deploy: neither app registration has a password or certificate (`az ad app credential
list` is empty; `deploy.sh` warns), each federated credential trusts its managed identity,
Teams messages and a Graph call work, and SQL, Search and Foundry use the web app's
managed identity. The deploy itself runs in Git Bash on Windows as on Linux and macOS
(`tests/test_deploy_script.py`: values reach `az` without Windows' `\r`, the code is zipped
without `zip`, `.sh` files keep LF, `az.cmd` is found), and the web app's identity gets its
SQL roles from `db_apply.py --grant` (`tests/test_db_apply.py`).

### CHK-06
**deploy** · Graph permissions on the app registration equal the table in
`specs/000-platform/plan.md`, with nothing extra.

### CHK-07
**deploy** · Clean redeploy: `infra/deploy.sh` into an empty subscription, then the
smoke test in `quickstart.md` §6, in under 1 hour.

### CHK-08
**deploy** · Tracing: one Teams question shows the agent run and each tool call (Agent
Framework spans) in Foundry tracing and Application Insights under one correlation ID,
with no message body in the logs or spans.

### CHK-09
**integration** · Planner sync: a task added directly in Planner appears as an unlinked
`task` row within 15 minutes; a deleted task gets `deleted_in_planner = 1`.

### CHK-10
**unit** · Jobs and intake: `/api/jobs/*` rejects calls without the scheduler's
managed-identity token from the Azure tenant (`tests/test_service_auth.py`); mail to an
unknown address is moved to `Unmatched` with no reply and no Evidence row.

### CHK-11
**unit** · Proactive messages: approval cards go only to the PM and deputy; digests only
to opted-in PMs; an empty digest is not sent; change alerts only to opted-in PMs and
deputies who have not muted them.

### CHK-12
**unit** · Response contract: an agent output missing `sources` or `gaps`, or not valid
JSON, is retried once and then replaced with the safe fallback card.

### CHK-13
**unit** (`tests/test_teams.py`) + **manual** · Channels: Miles does not reply to channel or
group-chat messages that don't @mention it; it does reply when @mentioned.

### CHK-14
**sql** · Trace: the same input gives identical rows on repeated runs; `max_depth` is
honoured; a cycle in the links terminates; a Requirement or Milestone reached at
depth > 0 is not expanded; the expected Phoenix fixture paths are returned.

### CHK-15
**unit** · Readiness rules: each RAG rule in `src/miles_service/readiness.py` has a test
for its boundary (overdue, no task, waived, risk score 15 vs 14, all done).

### CHK-16
**unit** · Redaction: customer terms, email addresses, phone numbers and project member
names are replaced with placeholders; case and punctuation variants are caught.

### CHK-17
**deploy** · Latency and cost: from the evaluation run's telemetry, p95 latency and cost
per change-impact check are within `NFR-PLT-01` and `NFR-PLT-02`.

### CHK-18
**integration** · *Why* note: every Planner task Miles creates has a description that
starts with `Why:` and the linked record codes; Miles never changes a task's status,
dates or assignees.

### CHK-19
**manual** · Mobile: proposal, digest and readiness cards are readable in Teams mobile,
with at most 10 items per section and a "more" line.

### CHK-20
**deploy** · Retention: Log Analytics / Application Insights retention is 30 days;
`change_request` rows have no automatic deletion; `planner_change` rows older than 90
days and `task_watch` rows of tasks with no links are deleted by the `expire` job.

### CHK-21
**unit** · Planner change rules (`tests/test_change_watch.py`): first sighting is a
baseline; same etag means no event; each event kind is detected; a task in another plan
is "moved", not "deleted"; a due date moved past the milestone turns it Red; attention vs
info levels; a card needs an attention item; no event is alerted twice; the send window
and mute are respected.

### CHK-22
**integration** · Alert timing and noise: in the rehearsal, a due date moved in Planner
reaches the PM within 20 minutes in working hours; a 200-task plan syncs within 60 s with
no Graph 429 errors; at most 3 alert cards per project per working day.

### CHK-23
**unit** · Kickoff (`tests/test_kickoff.py`): the form's required fields and per-field
errors; the pasted template prefills only known fields; project id and channel name are
valid and unique; the plus address; phase dates from the proposal's weeks, the even split
and the past-go-live warning; team name and alias (next number when taken); standard
channel by default, private only where turned on; documents must have been sent in chat;
the workspace step order (team first); a failed kickoff is undone by deleting the team;
finish steps retried, then handed to the PM after a day; an existing team, channel and
plan are reused, and only Miles's tasks are undone there.


### CHK-24
**integration** · Project team privacy (rehearsal tenant, R-17): after a kickoff, a
colleague who is not in the project's team cannot find or open the team, its channel,
its files or its plan; the PM, deputy and members can; @Miles in the project channel
reaches Miles. With private channels turned on: a person added to the team later does
not see the private channel.

### CHK-25
**unit** + **integration** · Site-grant service (`site_grant.py`,
`tests/test_site_grant.py`): it accepts calls only from the Miles service's caller
identity, with a token from the Azure tenant; it refuses a team Miles does not own, a
team whose alias lacks the project prefix, and a team older than 2 days; it grants
`write` to the Miles app only, on the team's site (and a private channel's site), once.
After deploy: the grant is visible in `GET /sites/{id}/permissions`, and Miles's own
identity cannot delete a team it did not create.

### CHK-26
**unit** · Prompt Shields and guardrails (`tests/test_agent_runner.py`): a flagged user
message stops the turn before the model; a flagged document is marked in the context and
reported as `suspected_injection` (and hidden in `withhold` mode, with code flags kept);
an outage gives `screening_unavailable`; long documents are split within the per-call
limits; stored verdicts are reused (only the user's message is screened), an
`unavailable` verdict is screened again, and nothing to screen makes no call; a content-filter error gives the `blocked_by_guardrail` answer. **deploy**: the
`miles-guardrails` policy is on every chat deployment.

### CHK-27
**unit** · Model choice (`tests/test_model_choice.py`): the cheapest candidate that meets
every threshold wins; a cheaper one that misses any threshold, or has a missing result,
is rejected with the reason; no eligible candidate means no change; the fast role is
judged on its own datasets plus access and injection.

### CHK-28
**deploy** · Release gate (`.github/workflows/eval.yml`) on a test deployment: our cases,
then Foundry's intent resolution, task adherence and tool call accuracy on the same
responses (each ≥ 90%), then the cloud red team (attack success ≤ 5%). The workflow signs
in to Azure with OIDC federation, no stored secret; reports are kept as a build artifact.

### CHK-29
**unit** · Long turns and state (`tests/test_background.py`): a fast answer is sent
inline; a slow one posts "Working on it…" and then replaces it; a failure replaces it with
an apology; a retried activity runs once; a card button returns a working card that is
replaced later; turns cut off by a restart are closed; in-memory state is refused in App
Service and Blob Storage is used. **deploy**: a change-impact question in Teams shows
"Working on it…" then the card in the same message, and restarting the web app mid-answer
gives the apology within 10 minutes.

### CHK-30
**unit** · Planner guard (`tests/test_plan_guard.py`): calls to a plan outside the scope
are refused before Graph and logged as `planner_scope_denied`; a known task moved to
another plan may be read but not written; kickoff adopts only the plan it created; only
`planner.py` and `workspace.py` call Planner. **deploy**: an Application Insights alert
fires on `planner_scope_denied`; Graph activity logs show Planner writes by the Miles app
only on project plans (R-22).
