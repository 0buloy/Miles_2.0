"""A message from Teams to Miles and back (FR-PLT-001, FR-PLT-011, R-24), against a pretend Teams.

The app is the real one, called over HTTP with signed tokens. Pretend are only Microsoft's signing
keys, Miles's own token, the answer from Microsoft Graph and the network to Teams."""

import asyncio
import importlib
import os
import sys
import time

import aiohttp
import jwt
import pytest
from aiohttp.test_utils import TestClient, TestServer
from cryptography.hazmat.primitives.asymmetric import rsa
from microsoft_agents.authentication.msal import MsalAuth
from microsoft_agents.hosting.core.authorization.jwt.jwt_token_validator import _JwkClientManager

from test_startup import BOT_APP, M365, clean_env, settings_of

BOT_SERVICE, ENTRA = (rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(2))
TEAMS = f"https://smba.trafficmanager.net/apac/{M365}/"
OUTSIDER = "99999999-9999-9999-9999-999999999999"
MILES = {"id": f"28:{BOT_APP}", "name": "Miles"}
CHANNEL = {"id": "19:delivery@thread.tacv2;messageid=1", "conversationType": "channel", "isGroup": True, "tenantId": M365}


def token(key=BOT_SERVICE, **claims):
    """The token Bot Service sends with a Teams message, or that token with other claims."""
    now = int(time.time())
    claims = {"iss": "https://api.botframework.com", "aud": BOT_APP, "serviceurl": TEAMS, "nbf": now, "exp": now + 3600, **claims}
    return jwt.encode({k: v for k, v in claims.items() if v}, key, algorithm="RS256", headers={"kid": "key"})


def activity(**changes):
    return {"type": "message", "id": "1735372800000", "channelId": "msteams", "serviceUrl": TEAMS, "text": "hi",
            "from": {"id": "29:dana", "name": "Dana", "aadObjectId": "66666666-6666-6666-6666-666666666666"},
            "recipient": MILES, "conversation": {"id": "a:chat", "conversationType": "personal", "tenantId": M365},
            "channelData": {"tenant": {"id": M365}}, **changes}


def mention(who):
    return {"type": "mention", "mentioned": who, "text": f"<at>{who['name']}</at>"}


@pytest.fixture(scope="module")
def miles():
    """The app with the settings infra/main.bicep gives it, but state in memory."""
    with pytest.MonkeyPatch.context() as patch:
        for name in set(os.environ) - set(clean_env()):
            patch.delenv(name)
        for name, value in {**settings_of("miles_service.app"), "MILES_STATE_STORAGE_URL": ""}.items():
            patch.setenv(name, value)
        sys.modules.pop("miles_service.app", None)
        yield importlib.import_module("miles_service.app")
        sys.modules.pop("miles_service.app", None)


class Delivered:
    """Teams' answer when it takes a message."""
    status = 201

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_error):
        pass

    async def text(self, encoding=None):
        return '{"id": "reply"}'


class Graph:
    def __init__(self, answer):
        self.answer = answer

    async def get(self, path):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    async def close(self):
        pass


@pytest.fixture
def send(miles, monkeypatch):
    """Send Miles an activity. Returns the HTTP status and what Miles sent out: (address, token, text)."""
    async def signing_key(self, address, header):
        return (BOT_SERVICE if address.startswith("https://login.botframework.com/") else ENTRA).public_key()

    async def own_token(self, *_args, **_kwargs):
        return "miles-token"

    sent, network = [], aiohttp.ClientSession._request

    async def request(session, method, address, **options):
        address = session._build_url(address)
        if address.host == "127.0.0.1":
            return await network(session, method, address, **options)
        if options["json"]["type"] != "typing":
            sent.append((str(address), session.headers["Authorization"], options["json"]["text"]))
        return Delivered()

    monkeypatch.setattr(_JwkClientManager, "get_signing_key", signing_key)
    monkeypatch.setattr(MsalAuth, "get_access_token", own_token)
    monkeypatch.setattr(aiohttp.ClientSession, "_request", request)

    def _send(body, bearer=None, graph=(200, {"value": []})):
        monkeypatch.setattr(miles, "GRAPH", Graph(graph))
        sent.clear()

        async def go():
            async with TestClient(TestServer(miles.create_app())) as client:
                response = await client.post("/api/messages", json=body, headers={"Authorization": f"Bearer {bearer or token()}"})
                return response.status

        return asyncio.run(go()), list(sent)

    return _send


@pytest.mark.parametrize(("bearer", "changes"), [
    # Miles's app is multi-tenant, so any tenant can get a genuine Entra token for it (R-24).
    (token(ENTRA, iss=f"https://sts.windows.net/{OUTSIDER}/", tid=OUTSIDER, serviceurl=None), {}),
    (token(ENTRA, iss=f"https://login.microsoftonline.com/{OUTSIDER}/v2.0", tid=OUTSIDER, serviceurl=None),
     {"serviceUrl": "https://attacker.example/"}),
    # The tenant where other people's bots get their tokens.
    (token(ENTRA, iss="https://sts.windows.net/d6d49420-f39b-4df7-a1dc-d59a935871db/", serviceurl=None), {}),
    (token(ENTRA), {}),                                              # says Bot Service, signed by someone else
    (token(aud=OUTSIDER), {}),                                       # for another bot
    (token(serviceurl=None), {"serviceUrl": "https://attacker.example/"}),   # the reply would leave Microsoft
    (token(), {"serviceUrl": "https://smba.trafficmanager.net.attacker.example/"}),
], ids=["any-tenant-v1", "any-tenant-v2", "other-bots", "wrong-signature", "another-bot", "reply-elsewhere", "lookalike-address"])
def test_a_made_up_teams_message_is_refused(send, bearer, changes):
    assert send(activity(**changes), bearer) == (401, [])


def test_a_message_gets_an_honest_reply_in_the_same_chat(send):
    status, [(address, bearer, text)] = send(activity())
    assert status == 202 and bearer == "Bearer miles-token"
    assert address == f"{TEAMS}v3/conversations/a:chat/activities/1735372800000"
    assert "I'm connected" in text and "can't answer project questions yet" in text


@pytest.mark.parametrize(("graph", "reason"), [
    ((403, {"error": {"code": "Authorization_RequestDenied"}}), "(403 Authorization_RequestDenied)"),
    ((502, {}), "(502)"),
    (TimeoutError(), "(TimeoutError)"),
])
def test_it_says_so_when_microsoft_365_refuses(send, graph, reason):
    _, [(_, _, text)] = send(activity(), graph=graph)
    assert "half connected" in text and reason in text


@pytest.mark.parametrize(("entities", "replies"), [([], 0), ([mention({"id": "29:sam", "name": "Sam"})], 0), ([mention(MILES)], 1)])
def test_in_a_channel_only_a_mention_gets_a_reply(send, entities, replies):
    """Teams sends Miles every message in its teams' channels (ChannelMessage.Read.Group)."""
    status, sent = send(activity(conversation=CHANNEL, entities=entities, text="<at>Miles</at> hi"))
    assert (status, len(sent)) == (202, replies)


@pytest.mark.parametrize(("added", "greetings"), [([MILES], 1), ([{"id": "29:sam"}, MILES], 1), ([{"id": "29:sam"}], 0)])
def test_it_greets_when_miles_is_added_not_when_a_person_joins(send, added, greetings):
    status, sent = send(activity(type="conversationUpdate", membersAdded=added, text=None))
    assert status in (200, 202) and [text.startswith("Hi, I'm Miles.") for *_, text in sent] == [True] * greetings


def test_another_tenant_gets_no_reply(send):
    assert send(activity(conversation={"id": "a:chat", "conversationType": "personal", "tenantId": OUTSIDER})) == (202, [])


def test_the_text_of_an_error_stays_out_of_the_chat(send, miles, monkeypatch):
    async def broken(_graph):
        raise RuntimeError("login failed for miles-sql")

    monkeypatch.setattr(miles.teams, "connection_report", broken)
    status, [(_, _, text)] = send(activity())
    assert status == 202 and text == miles.FAILED

    async def no_storage(*_args, **_kwargs):
        raise RuntimeError("storage is down")

    monkeypatch.setattr(miles.AGENT_APP, "_initialize_state", no_storage)
    assert len(send(activity())[1]) == 1
    # Nobody asked Miles anything here, so nobody gets an apology.
    assert send(activity(conversation=CHANNEL)) == (500, [])
    assert send(activity(conversation={"id": "a:chat", "conversationType": "personal", "tenantId": OUTSIDER})) == (500, [])
