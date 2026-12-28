"""Teams endpoint, card verbs and job endpoints (000 plan, T016).

Run locally:  python -m miles_service.app   (needs the settings in config.py and
the Agents SDK `Connections__...` settings for the bot's app registration).
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

from aiohttp import web
from microsoft_agents.activity import load_configuration_from_env
from microsoft_agents.authentication.msal import MsalConnectionManager
from microsoft_agents.hosting.aiohttp import CloudAdapter, jwt_authorization_decorator, start_agent_process
from microsoft_agents.hosting.core import (
    AgentApplication, ApplicationOptions, OutboundHostValidator, TurnContext, TurnState,
)

from . import approvals, health, identity, jobs, service_auth, setup_pages, teams, telemetry
from .background import FAILED, BackgroundReplies, SqlTurnLog
from .config import Settings
from .credentials import app_credential
from .graph import HttpGraph
from .state import make_storage

SETTINGS = Settings.from_env()
telemetry.setup(SETTINGS.appinsights_connection_string)

SDK_CONFIG = load_configuration_from_env(os.environ)
CONNECTIONS = MsalConnectionManager(config=SDK_CONFIG)
# Replies carry the bot's token, so they go to Microsoft's addresses only. The SDK leaves this off.
ADAPTER = CloudAdapter(connection_manager=CONNECTIONS, host_validator=OutboundHostValidator(enabled=True))
# Blob Storage in Azure, so conversation state survives restarts (state.py, FR-PLT-021).
AGENT_APP = AgentApplication[TurnState](
    ApplicationOptions(storage=make_storage(SETTINGS), adapter=ADAPTER), connection_manager=CONNECTIONS
)
# Agent turns answer inline when fast, else "Working on it…" and finish in the background (FR-PLT-021).
REPLIES = BackgroundReplies(ADAPTER, SETTINGS.bot_app_id, SqlTurnLog())
# Microsoft 365, as the Miles app and without a secret (R-18).
GRAPH = HttpGraph(app_credential(SETTINGS))
# Signing keys of the Azure tenant, for the scheduler's job calls (fetched on first use, cached).
JOB_KEYS = service_auth.jwks_resolver(SETTINGS.azure_tenant_id or SETTINGS.m365_tenant_id)

CAPTURE_REQUEST = re.compile(r"\bcapture\b.*\bdecisions?\b", re.I)
BOT_SERVICE = "https://api.botframework.com"  # who issues the token of every real Teams message


async def on_turn_error(context: TurnContext, error: Exception) -> None:
    """The SDK has logged the error, and on its own would also post its text in the chat. Miles
    apologises instead, and only to someone in our tenant who wrote to it."""
    if not (teams.is_for_miles(context.activity) and identity.from_tenant(context.activity, SETTINGS.m365_tenant_id)):
        raise error
    await context.send_activity(FAILED)


ADAPTER.on_turn_error = on_turn_error


@AGENT_APP.before_turn
async def only_the_microsoft_365_tenant(context: TurnContext, state: TurnState) -> bool:
    """Miles's app is multi-tenant when Azure is another tenant (R-24), so anyone could upload
    it to their own Teams. Every activity from another tenant (message, card tap, install)
    stops here, before any handler runs, and is logged as a security event (CHK-01)."""
    if identity.from_tenant(context.activity, SETTINGS.m365_tenant_id):
        return True
    logging.getLogger("miles.app").warning("foreign_tenant_refused", extra={"security_event": True})
    return False


@AGENT_APP.conversation_update("membersAdded")
async def on_installed(context: TurnContext, state: TurnState) -> None:
    """Miles says hello when it is added. Still to come: store the conversation reference (FR-PLT-016, T019),
    and a welcome card with the digest and change-alert opt-ins (FR-DIG-007, FR-ALR-008, T506)."""
    if teams.was_added(context.activity):
        await context.send_activity(teams.WELCOME)


@AGENT_APP.message()
async def on_message(context: TurnContext, state: TurnState) -> None:
    """For now Miles says whether it is connected (R-24). 000 plan steps 1–8 replace that (T008, T016):

    1. caller = identity.caller_from_activity(context.activity, SETTINGS.m365_tenant_id, roles_from_sql)
    2. Personal chat: files the PM sends (supportsFiles) are staged in kickoff_document for
       that PM only, to be named on the kickoff form (002, FR-KO-021, T218).
    3. Resolve the project (channel -> its project team's group ID; chat -> caller's projects; else picker card).
    4. Kickoff / decision-capture requests get their untrusted inputs attached (002, 004).
    5. REPLIES.message(context, work) where work runs AgentRunner.run(TurnInput(...)) and returns
       cards.answer_card(...) or the match / proposal card. TurnInput.prescreened carries the
       stored Prompt Shields verdicts of the evidence it attaches (FR-PLT-018).
       The runner is built once at start-up (research R-07, R-18, R-19):
         credential = DefaultAzureCredential()            # the web app's managed identity
         registry = ToolRegistry(load_tool_contracts(SETTINGS.contracts_dir))
         RUNNER = AgentRunner(
             foundry_agent(SETTINGS, credential, registry), registry, load_response_schema(...),
             services, SETTINGS,
             shield=PromptShields(SETTINGS.foundry_account_endpoint, credential),
             fast_agent=foundry_agent(SETTINGS, credential, registry, SETTINGS.fast_agent_name)
                        if SETTINGS.fast_agent_name else None)
    """
    if teams.is_for_miles(context.activity):
        await context.send_activity(await teams.connection_report(GRAPH))


@AGENT_APP.adaptive_card.action_execute("approveProposal")
async def on_approve(context: TurnContext, state: TurnState, data: Any) -> Any:
    """Role, expiry, staleness and idempotency are checked inside approvals.apply() (FR-PLT-008).

    Applying can be slow (a kickoff creates a team, which takes up to a minute), so it runs
    through REPLIES.card_action: the card turns into "Applying…" at once and is replaced by
    the result card when apply() ends (FR-PLT-021)."""
    raise NotImplementedError("T014, T016: call approvals.apply and refresh the card")


@AGENT_APP.adaptive_card.action_execute("rejectProposal")
async def on_reject(context: TurnContext, state: TurnState, data: Any) -> Any:
    raise NotImplementedError("T014, T016: approvals.reject")


@AGENT_APP.adaptive_card.action_execute(re.compile(
    r"^(confirmMatch|pickProject|proposeRevert|proposeDigestLinks|digestOptOut"
    r"|checkReadiness|proposeUnlink|muteAlerts|alertsOptIn|alertsOptOut"
    r"|submitKickoffForm|editKickoffForm|cancelKickoff|refresh\w+)$"))
async def on_other_verbs(context: TurnContext, state: TurnState, data: Any) -> Any:
    """confirmMatch (001 turn 2), pickProject (FR-PLT-003), proposeRevert (FR-PLT-009),
    proposeDigestLinks (FR-DIG-004), digestOptOut (FR-DIG-007), checkReadiness and
    proposeUnlink (FR-ALR-006, FR-ALR-009), muteAlerts / alertsOptIn / alertsOptOut
    (FR-ALR-008), submitKickoffForm / editKickoffForm / cancelKickoff (FR-KO-010, FR-KO-011),
    refreshKickoffForm (lists newly sent documents, keeps the values; FR-KO-021),
    refresh* (R-08 approver view).

    Verbs that run the agent (confirmMatch, checkReadiness, proposeRevert, proposeDigestLinks,
    proposeUnlink) return REPLIES.card_action(context, work, working_card) (FR-PLT-021)."""
    raise NotImplementedError("T102, T008, T504, T506, T804, T805, T210, T211, T218")


@jwt_authorization_decorator  # /api/messages only: the token's signature, and that it is for the bot app
async def messages(request: web.Request) -> web.StreamResponse:
    """The SDK doesn't check who issued the token. Miles's app is multi-tenant (R-24), so any tenant can
    get a genuine Entra token for it and send a made-up message in anyone's name. The SDK's own setting
    for this still trusts the tenant that other people's bots sign in to, so Miles checks it (CHK-01)."""
    if request["claims_identity"].get_claim_value("iss") != BOT_SERVICE:
        logging.getLogger("miles.app").warning("message_not_from_teams_refused", extra={"security_event": True})
        return web.json_response({"error": "This isn't a message from Teams."}, status=401)
    return await start_agent_process(request, request.app["agent_app"], request.app["adapter"])


async def run_job(request: web.Request) -> web.Response:
    """Called by a scheduler Logic App with its managed identity. Nothing runs unless the
    token is from the Azure tenant, for the bot app, from that identity (CHK-10, R-24)."""
    name = request.match_info["name"]
    if name not in jobs.JOBS:
        raise web.HTTPNotFound()
    try:
        await service_auth.authorize(request.headers, jobs.caller_policy(SETTINGS), JOB_KEYS)
    except service_auth.ServiceAuthError as refused:
        return web.json_response({"error": refused.reason}, status=refused.status)
    return web.json_response(await jobs.run_job(name))


def create_app() -> web.Application:
    # No global JWT middleware: /api/jobs/* is called by the Logic App's managed identity, not Bot Service.
    app = web.Application()
    app.router.add_post("/api/messages", messages)
    app.router.add_post("/api/jobs/{name}", run_job)
    app.router.add_get(setup_pages.PATH, setup_pages.consented)  # after the admin-consent links
    app.router.add_get(health.PATH, health.health)
    app["agent_configuration"] = SDK_CONFIG  # the token check on /api/messages: only tokens for the bot app
    app["agent_app"] = AGENT_APP
    app["adapter"] = ADAPTER

    async def close_graph(_app: web.Application) -> None:
        await GRAPH.close()

    app.on_cleanup.append(close_graph)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "3978")))
