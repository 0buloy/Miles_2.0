"""Site-grant service: gives Miles `write` on a new project team's site, and nothing else
(002 plan, FR-KO-020, CHK-25, research R-24).

Why it exists: Miles holds only `Sites.Selected`, so each new team's site has to be granted
to it, and the identity that can grant (`Sites.FullControl.All`) must not be Miles's own.
With Azure and Microsoft 365 in different tenants, a Logic App's managed identity only
gets tokens from its own (Azure) tenant, and Logic Apps has no documented way to trade it
for a token from the other tenant (community reports say it can't; R-24). So this small
service runs the checks in code, as its own web app (same
App Service plan, same code package) with its own managed identity. Its app registration
("Miles site grant") trusts that identity, so there is no secret; it lives in the Azure
tenant and is consented in the Microsoft 365 tenant with `Sites.FullControl.All`,
`Group.Read.All`, `Channel.ReadBasic.All` and the read-only `Application.Read.All`. Miles's
web app never holds that identity.

    POST /api/grant  {"teamId": "<group id>", "channelId": "<private or shared channel id, optional>"}

- Caller: only the Miles service's site-grant caller identity (`service_auth`, 401/403).
- Grants only if the Miles app owns the team's group, the group's alias starts with the
  project prefix, and the group is less than 2 days old (403 otherwise). Ownership is read
  from Miles's side (its `ownedObjects`, hence `Application.Read.All`): Microsoft documents
  that Graph v1.0 does not list apps among a group's owners.
- Finds the sites itself: the team's site, and a private or shared channel's own site
  (a standard channel's files are in the team's site). Makes sure the **Miles app** has
  `write` there (idempotent, so `planner-sync` can retry), and grants nobody else.
- 409 while Teams is still creating a site; 503 if Graph is busy; 502 if the site-grant app
  has no access in the Microsoft 365 tenant (consent missing or out of date). The caller
  retries all three (planner-sync, for up to 24 hours).
- Every decision is logged as a security event.

Run: `python -m miles_service.site_grant` (infra/main.bicep sets it as the start command).
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol
from urllib.parse import quote

from aiohttp import web

from . import service_auth
from .config import ConfigError

log = logging.getLogger("miles.site_grant")

GRAPH = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
CHANNEL_ID = re.compile(r"^19:[A-Za-z0-9_.\-]+@thread\.(tacv2|skype)$")
WRITE_ROLES = {"write", "owner", "fullcontrol"}
MAX_OWNED_PAGES = 20  # Miles owns one group per project; 20 pages is thousands of objects
REFUSED = "Only new project teams that Miles owns."


def _req(env: dict[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"Missing required setting {name}")
    return value


@dataclass(frozen=True)
class SiteGrantSettings:
    m365_tenant_id: str        # where the teams and sites are; Graph tokens come from here
    azure_tenant_id: str       # where the caller's managed identity is; its tokens come from here
    app_id: str                # the "Miles site grant" app registration
    identity_client_id: str    # the managed identity that app trusts (no secret)
    caller_object_id: str      # the Miles service's site-grant caller identity: the only caller
    miles_app_id: str          # the only app this service ever grants
    team_alias_prefix: str = "proj-"
    max_age_days: int = 2

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "SiteGrantSettings":
        env = dict(os.environ if env is None else env)
        m365 = _req(env, "MILES_M365_TENANT_ID")
        return cls(
            m365_tenant_id=m365,
            azure_tenant_id=env.get("MILES_AZURE_TENANT_ID", "").strip() or m365,
            app_id=_req(env, "MILES_SITE_GRANT_APP_ID"),
            identity_client_id=_req(env, "MILES_SITE_GRANT_IDENTITY_CLIENT_ID"),
            caller_object_id=_req(env, "MILES_SITE_GRANT_CALLER_OBJECT_ID"),
            miles_app_id=_req(env, "MILES_BOT_APP_ID"),
            team_alias_prefix=env.get("MILES_TEAM_ALIAS_PREFIX", "proj-"),
            max_age_days=int(env.get("MILES_SITE_GRANT_MAX_AGE_DAYS", "2")),
        )

    def caller_policy(self) -> service_auth.CallerPolicy:
        return service_auth.CallerPolicy.for_app(self.azure_tenant_id, self.app_id, [self.caller_object_id])


class Graph(Protocol):
    async def get(self, path: str) -> tuple[int, dict[str, Any]]: ...
    async def post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]: ...
    async def patch(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]: ...


class HttpGraph:
    """Microsoft Graph over aiohttp, with app tokens for the Microsoft 365 tenant."""

    def __init__(self, credential: Any) -> None:
        self._credential = credential
        self._session: Any = None

    async def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        import aiohttp

        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30))
        token = (await self._credential.get_token(GRAPH_SCOPE)).token
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        async with self._session.request(method, GRAPH + path, json=body, headers=headers) as response:
            try:
                data = await response.json(content_type=None)
            except ValueError:
                data = {}
            return response.status, data if isinstance(data, dict) else {}

    async def get(self, path: str) -> tuple[int, dict[str, Any]]:
        return await self._call("GET", path)

    async def post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return await self._call("POST", path, body)

    async def patch(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return await self._call("PATCH", path, body)

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
        await self._credential.close()


@dataclass(frozen=True)
class GrantResult:
    status: int
    body: dict[str, Any]


class _GraphFailed(Exception):
    """Graph could not answer about this team now: busy, not ready, or no access."""

    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


def _parse_time(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def _raise_for(status: int) -> None:
    """Answers that say nothing about the team: Graph busy (429, 5xx), or the site-grant app
    without access in the Microsoft 365 tenant (401, 403: consent missing or out of date)."""
    if status in (401, 403, 429) or status >= 500:
        raise _GraphFailed(status)


NO_ACCESS = ("The site-grant app may not do this in the Microsoft 365 tenant. Has the admin opened its "
             "consent link (again, after a permission change)? See quickstart §3.1.")


def _is_for(permission: dict[str, Any], app_id: str) -> bool:
    identities = (permission.get("grantedToIdentitiesV2") or []) + (permission.get("grantedToIdentities") or [])
    return any(str(((i or {}).get("application") or {}).get("id", "")).lower() == app_id.lower() for i in identities)


async def _ensure_write(graph: Graph, site_id: str, miles_app_id: str) -> str:
    """'exists', 'raised' (read became write) or 'granted'; raises _GraphFailed if Graph could not do it now."""
    status, current = await graph.get(f"/sites/{site_id}/permissions")
    _raise_for(status)
    mine = [p for p in current.get("value", []) if _is_for(p, miles_app_id)] if status == 200 else []
    for permission in mine:
        roles = permission.get("roles")
        if not roles and permission.get("id"):  # the list may leave the roles out: read the grant itself
            status, full = await graph.get(f"/sites/{site_id}/permissions/{quote(str(permission['id']))}")
            _raise_for(status)
            roles = full.get("roles") if status == 200 else []
        if WRITE_ROLES & {str(r).lower() for r in roles or []}:
            return "exists"
    if mine and mine[0].get("id"):  # Miles has a weaker grant (read): raise it, don't add a second one
        status, _ = await graph.patch(f"/sites/{site_id}/permissions/{quote(str(mine[0]['id']))}", {"roles": ["write"]})
        if status == 200:
            return "raised"
        raise _GraphFailed(status)
    status, _ = await graph.post(f"/sites/{site_id}/permissions", {
        "roles": ["write"],
        "grantedToIdentities": [{"application": {"id": miles_app_id, "displayName": "Miles"}}],
    })
    if status in (200, 201):
        return "granted"
    raise _GraphFailed(status)


async def _miles_owns(graph: Graph, miles_app_id: str, team_id: str) -> bool:
    """Is the group among the objects the Miles app owns? Raises _GraphFailed if Graph could not say."""
    path = f"/servicePrincipals(appId='{quote(miles_app_id)}')/ownedObjects"
    for _ in range(MAX_OWNED_PAGES):
        status, page = await graph.get(path)
        _raise_for(status)
        if status != 200:
            return False
        if any(str(o.get("id", "")).lower() == team_id.lower() for o in page.get("value", [])):
            return True
        next_link = str(page.get("@odata.nextLink", ""))
        if not next_link.startswith(GRAPH + "/"):  # the last page, or a link off Graph: stop
            return False
        path = next_link[len(GRAPH):]
    return False


def _event(outcome: str, team_id: str, **fields: Any) -> None:
    log.warning("site_grant_%s", outcome, extra={"security_event": True, "team_id": team_id, **fields})


async def grant(graph: Graph, settings: SiteGrantSettings, team_id: str, channel_id: str | None = None,
                now: datetime | None = None) -> GrantResult:
    """The checks and grants described in the module docstring."""
    now = now or datetime.now(timezone.utc)
    if not GUID.match(team_id or ""):
        return GrantResult(400, {"error": "teamId must be a group ID."})
    if channel_id is not None and not CHANNEL_ID.match(channel_id):
        return GrantResult(400, {"error": "channelId must be a Teams channel ID."})
    team = quote(team_id)
    try:
        status, group = await graph.get(f"/groups/{team}?$select=id,mailNickname,createdDateTime")
        _raise_for(status)
        if status != 200:
            _event("refused", team_id, reason="group not readable", graph_status=status)
            return GrantResult(403, {"error": REFUSED})
        miles_owns = await _miles_owns(graph, settings.miles_app_id, team_id)
        alias_ok = str(group.get("mailNickname", "")).lower().startswith(settings.team_alias_prefix.lower())
        created = _parse_time(group.get("createdDateTime", ""))
        is_new = created is not None and now - created < timedelta(days=settings.max_age_days)
        if not (miles_owns and alias_ok and is_new):
            _event("refused", team_id, miles_owns=miles_owns, alias_ok=alias_ok, is_new=is_new)
            return GrantResult(403, {"error": REFUSED})

        status, site = await graph.get(f"/groups/{team}/sites/root?$select=id")
        _raise_for(status)
        if status != 200 or not site.get("id"):
            return GrantResult(409, {"error": "The team's site is not ready yet; try again later."})
        team_site = site["id"]
        team_outcome = await _ensure_write(graph, team_site, settings.miles_app_id)

        channel_site = None
        if channel_id:
            channel = quote(channel_id)
            status, info = await graph.get(f"/teams/{team}/channels/{channel}?$select=id,membershipType")
            _raise_for(status)
            if status != 200:
                _event("refused", team_id, reason="channel not in team", graph_status=status)
                return GrantResult(403, {"error": "The channel is not in this team."})
            if str(info.get("membershipType", "")).lower() in {"private", "shared"}:
                status, folder = await graph.get(f"/teams/{team}/channels/{channel}/filesFolder")
                _raise_for(status)
                channel_site = ((folder.get("parentReference") or {}).get("siteId")) if status == 200 else None
                if not channel_site:
                    return GrantResult(409, {"error": "The channel's site is not ready yet; try again later."})
                await _ensure_write(graph, channel_site, settings.miles_app_id)
    except _GraphFailed as failed:
        if failed.status in (401, 403):
            _event("no_access", team_id, graph_status=failed.status)
            return GrantResult(502, {"error": NO_ACCESS})
        if failed.status in (404, 409, 429) or failed.status >= 500:
            return GrantResult(503, {"error": f"Microsoft Graph could not do it now ({failed.status}); try again later."})
        _event("graph_refused", team_id, graph_status=failed.status)
        return GrantResult(502, {"error": f"Microsoft Graph refused the request ({failed.status})."})

    _event("granted", team_id, team_site=team_site, channel_site=channel_site, team_outcome=team_outcome)
    return GrantResult(200, {"teamSiteId": team_site, "channelSiteId": channel_site})


SETTINGS_KEY = web.AppKey("settings", SiteGrantSettings)
GRAPH_KEY = web.AppKey("graph", object)
KEYS_KEY = web.AppKey("resolve_key", object)


async def handle_grant(request: web.Request) -> web.Response:
    settings = request.app[SETTINGS_KEY]
    try:
        claims = await service_auth.authorize(request.headers, settings.caller_policy(), request.app[KEYS_KEY])
    except service_auth.ServiceAuthError as refused:
        log.warning("site_grant_caller_refused", extra={"security_event": True, "reason": refused.reason})
        return web.json_response({"error": refused.reason}, status=refused.status)
    try:
        body = await request.json()
    except ValueError:
        return web.json_response({"error": "The body must be JSON."}, status=400)
    team_id = body.get("teamId") if isinstance(body, dict) else None
    channel_id = body.get("channelId") if isinstance(body, dict) else None
    if not isinstance(team_id, str) or (channel_id is not None and not isinstance(channel_id, str)):
        return web.json_response({"error": "teamId (and an optional channelId) must be strings."}, status=400)
    result = await grant(request.app[GRAPH_KEY], settings, team_id, channel_id or None)
    log.info("site_grant_call", extra={"caller_oid": claims.get("oid"), "status": result.status})
    return web.json_response(result.body, status=result.status)


async def health(_: web.Request) -> web.Response:
    return web.Response(text="ok")


def create_app(settings: SiteGrantSettings | None = None, graph: Graph | None = None,
               resolve_key: service_auth.KeyResolver | None = None) -> web.Application:
    settings = settings or SiteGrantSettings.from_env()
    if graph is None:
        from .credentials import federated_app_credential

        graph = HttpGraph(federated_app_credential(settings.m365_tenant_id, settings.app_id, settings.identity_client_id))
    app = web.Application()
    app[SETTINGS_KEY] = settings
    app[GRAPH_KEY] = graph
    app[KEYS_KEY] = resolve_key or service_auth.jwks_resolver(settings.azure_tenant_id)
    app.router.add_post("/api/grant", handle_grant)
    app.router.add_get("/healthz", health)

    async def close_graph(app: web.Application) -> None:
        close = getattr(app[GRAPH_KEY], "close", None)
        if close is not None:
            await close()

    app.on_cleanup.append(close_graph)
    return app


if __name__ == "__main__":
    from .telemetry import setup

    setup(os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING") or None, agent_spans=False)
    web.run_app(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
