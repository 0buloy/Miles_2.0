"""Site-grant service (002 plan, FR-KO-020, CHK-25): Miles gets `write` on a new project
team's site, and nothing else, with no secret across the two tenants (R-24)."""

import asyncio
import time
from datetime import datetime, timedelta, timezone

import jwt
from aiohttp.test_utils import TestClient, TestServer
from cryptography.hazmat.primitives.asymmetric import rsa

from miles_service import site_grant
from miles_service.site_grant import SiteGrantSettings

M365 = "22222222-2222-2222-2222-222222222222"
AZURE = "44444444-4444-4444-4444-444444444444"
MILES = "11111111-1111-1111-1111-111111111111"
GRANT_APP = "55555555-5555-5555-5555-555555555555"
CALLER = "66666666-6666-6666-6666-666666666666"
TEAM = "0f0e0d0c-0b0a-0908-0706-050403020100"
PRIVATE = "19:abcDEF123_private@thread.tacv2"
STANDARD = "19:general-standard@thread.tacv2"
NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
SETTINGS = SiteGrantSettings(m365_tenant_id=M365, azure_tenant_id=AZURE, app_id=GRANT_APP,
                             identity_client_id="mi-client", caller_object_id=CALLER, miles_app_id=MILES)
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


OWNED = f"/servicePrincipals(appId='{MILES}')/ownedObjects"


class FakeGraph:
    def __init__(self, alias="proj-unicorn", age=timedelta(hours=3), owned=(TEAM,), site=(200, "team-site"),
                 channel_type="private", existing=(), fail=None, pages=None, list_roles=False, fail_status=429):
        self.alias, self.age, self.owned, self.site = alias, age, owned, site
        self.list_roles = list_roles  # existing: ((app id, roles), ...)
        self.fail_status = fail_status
        self.pages = pages  # {path: page} to test paging of Miles's owned objects
        self.channel_type, self.existing, self.fail = channel_type, existing, fail
        self.gets: list[str] = []
        self.posts: list[tuple[str, dict]] = []
        self.patches: list[tuple[str, dict]] = []

    async def get(self, path):
        self.gets.append(path)
        if self.fail and self.fail in path:
            return self.fail_status, {}
        if path.startswith(f"/groups/{TEAM}?"):
            return 200, {"id": TEAM, "mailNickname": self.alias, "createdDateTime": (NOW - self.age).isoformat()}
        if self.pages is not None and path in self.pages:
            return 200, self.pages[path]
        if path == OWNED:
            return 200, {"value": [{"@odata.type": "#microsoft.graph.group", "id": g} for g in self.owned]}
        if path.endswith("/sites/root?$select=id"):
            return self.site[0], {"id": self.site[1]} if self.site[0] == 200 else {}
        if path.endswith("/permissions"):
            # Like Graph's list, the roles may be left out; then each grant is read on its own.
            return 200, {"value": [{"id": f"perm-{a}", "grantedToIdentitiesV2": [{"application": {"id": a}}],
                                    **({"roles": roles} if self.list_roles else {})}
                                   for a, roles in self.existing]}
        if "/permissions/perm-" in path:
            app_id = path.rsplit("/perm-", 1)[1]
            return 200, {"id": f"perm-{app_id}", "roles": dict(self.existing)[app_id]}
        if path.endswith("/filesFolder"):
            return 200, {"parentReference": {"siteId": "channel-site"}}
        if "/channels/" in path:
            if self.channel_type is None:
                return 404, {}
            return 200, {"membershipType": self.channel_type}
        return 404, {}

    async def post(self, path, body):
        self.posts.append((path, body))
        return 201, {"id": "perm"}

    async def patch(self, path, body):
        self.patches.append((path, body))
        return 200, {"id": path.rsplit("/", 1)[1], **body}


def run(graph, team=TEAM, channel=None):
    return asyncio.run(site_grant.grant(graph, SETTINGS, team, channel, now=NOW))


def granted_apps(graph):
    return {i["application"]["id"] for _, body in graph.posts for i in body["grantedToIdentities"]}


def test_grants_write_to_miles_on_a_new_project_team():
    graph = FakeGraph()
    result = run(graph)
    assert result.status == 200 and result.body == {"teamSiteId": "team-site", "channelSiteId": None}
    assert graph.posts == [("/sites/team-site/permissions", {
        "roles": ["write"], "grantedToIdentities": [{"application": {"id": MILES, "displayName": "Miles"}}]})]


def test_a_private_channel_also_gets_its_own_site_granted():
    graph = FakeGraph(channel_type="private")
    result = run(graph, channel=PRIVATE)
    assert result.status == 200 and result.body["channelSiteId"] == "channel-site"
    assert [p for p, _ in graph.posts] == ["/sites/team-site/permissions", "/sites/channel-site/permissions"]
    assert granted_apps(graph) == {MILES}


def test_a_standard_channel_uses_the_team_site_only():
    graph = FakeGraph(channel_type="standard")
    result = run(graph, channel=STANDARD)
    assert result.status == 200 and result.body["channelSiteId"] is None
    assert [p for p, _ in graph.posts] == ["/sites/team-site/permissions"]


def test_a_second_call_grants_nothing_new():
    for list_roles in (False, True):  # whether or not Graph's list includes the roles
        graph = FakeGraph(existing=((MILES, ["write"]),), list_roles=list_roles)
        assert run(graph).status == 200 and graph.posts == [] and graph.patches == []


def test_a_read_grant_is_raised_to_write_not_doubled():
    graph = FakeGraph(existing=(("other-app", ["write"]), (MILES, ["read"])))
    assert run(graph).status == 200 and graph.posts == []
    assert graph.patches == [(f"/sites/team-site/permissions/perm-{MILES}", {"roles": ["write"]})]


def test_another_apps_grant_is_left_alone():
    graph = FakeGraph(existing=(("other-app", ["write"]),))
    assert run(graph).status == 200 and graph.patches == [] and granted_apps(graph) == {MILES}


def test_refuses_teams_miles_does_not_own():
    assert run(graph := FakeGraph(owned=("another-group",))).status == 403 and graph.posts == []
    # The group must be one Miles owns exactly, not an ID that merely contains it.
    assert run(graph := FakeGraph(owned=(TEAM + "0",))).status == 403 and graph.posts == []


def test_ownership_is_read_from_miles_side_across_pages():
    """Graph v1.0 doesn't list apps among a group's owners, so Miles's owned objects are read."""
    second = "/servicePrincipals/sp/ownedObjects?$skiptoken=2"
    graph = FakeGraph(pages={
        OWNED: {"value": [{"id": "other"}], "@odata.nextLink": site_grant.GRAPH + second},
        second: {"value": [{"id": TEAM}]},
    })
    assert run(graph).status == 200 and second in graph.gets
    assert not any("/owners" in path for path in graph.gets)


def test_a_next_link_off_graph_is_not_followed():
    graph = FakeGraph(pages={OWNED: {"value": [], "@odata.nextLink": "https://evil.example/v1.0/x"}})
    assert run(graph).status == 403 and graph.posts == []


def test_refuses_teams_without_the_project_alias_prefix():
    assert run(graph := FakeGraph(alias="finance-team")).status == 403 and graph.posts == []


def test_refuses_teams_older_than_two_days():
    assert run(graph := FakeGraph(age=timedelta(days=3))).status == 403 and graph.posts == []


def test_refuses_ids_that_are_not_ids_before_calling_graph():
    graph = FakeGraph()
    assert run(graph, team="../sites/root").status == 400
    assert run(graph, channel="19:x/../../sites@thread.tacv2").status == 400
    assert graph.gets == [] and graph.posts == []


def test_refuses_a_channel_from_another_team():
    graph = FakeGraph(channel_type=None)
    assert run(graph, channel=PRIVATE).status == 403
    assert [p for p, _ in graph.posts] == ["/sites/team-site/permissions"]  # its own team only


def test_says_try_again_while_the_site_is_not_ready_or_graph_is_busy():
    assert run(FakeGraph(site=(404, ""))).status == 409
    assert run(FakeGraph(fail="/ownedObjects")).status == 503


def test_missing_consent_is_named_not_mistaken_for_a_refusal():
    """An admin who hasn't consented (or not since a permission was added) sees why."""
    for status in (401, 403):
        result = run(FakeGraph(fail="/ownedObjects", fail_status=status))
        assert result.status == 502 and "consent" in result.body["error"]


def test_settings_come_from_the_environment():
    env = {"MILES_M365_TENANT_ID": M365, "MILES_SITE_GRANT_APP_ID": GRANT_APP,
           "MILES_SITE_GRANT_IDENTITY_CLIENT_ID": "mi", "MILES_SITE_GRANT_CALLER_OBJECT_ID": CALLER,
           "MILES_BOT_APP_ID": MILES}
    one = SiteGrantSettings.from_env(env)
    assert one.azure_tenant_id == M365 and one.team_alias_prefix == "proj-"
    two = SiteGrantSettings.from_env({**env, "MILES_AZURE_TENANT_ID": AZURE})
    assert two.caller_policy().tenant_id == AZURE  # the caller's token is from the Azure tenant


# ---------- over HTTP, with the caller check ----------

def caller_token(oid=CALLER, tenant=AZURE):
    now = int(time.time())
    return jwt.encode({"iss": f"https://sts.windows.net/{tenant}/", "aud": f"api://{GRANT_APP}", "tid": tenant,
                       "oid": oid, "iat": now, "nbf": now, "exp": now + 600}, KEY, algorithm="RS256")


def call(headers, body):
    graph = FakeGraph()

    async def go():
        app = site_grant.create_app(SETTINGS, graph, resolve_key=lambda _t: KEY.public_key())
        async with TestClient(TestServer(app)) as client:
            response = await client.post("/api/grant", json=body, headers=headers)
            return response.status, await response.json()

    status, payload = asyncio.run(go())
    return status, payload, graph


def test_http_grants_for_the_miles_service_identity():
    status, payload, graph = call({"Authorization": f"Bearer {caller_token()}"}, {"teamId": TEAM})
    assert status == 200 and payload["teamSiteId"] == "team-site" and granted_apps(graph) == {MILES}


def test_http_refuses_everyone_else():
    for headers, expected in [
        ({}, 401),                                                                 # no token
        ({"Authorization": f"Bearer {caller_token(oid='77777777-7777-7777-7777-777777777777')}"}, 403),
        ({"Authorization": f"Bearer {caller_token(tenant=M365)}"}, 401),           # wrong tenant
    ]:
        status, _, graph = call(headers, {"teamId": TEAM})
        assert status == expected and graph.gets == [] and graph.posts == []


def test_http_checks_the_body():
    headers = {"Authorization": f"Bearer {caller_token()}"}
    assert call(headers, {"teamId": 5})[0] == 400
    assert call(headers, ["not", "an", "object"])[0] == 400
