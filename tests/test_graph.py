"""The small Graph client: right address, token and body out; status and JSON back."""

import asyncio
from types import SimpleNamespace

from aiohttp import web
from aiohttp.test_utils import TestServer

from miles_service import graph


class Credential:
    closed = False

    async def get_token(self, scope):
        assert scope == "https://graph.microsoft.com/.default"
        return SimpleNamespace(token="app-token")

    async def close(self):
        self.closed = True


def test_it_sends_the_token_and_body_and_returns_the_status_and_json(monkeypatch):
    seen = []

    async def answer(request):
        seen.append((request.method, request.path_qs, request.headers["Authorization"], await request.text()))
        if request.method == "POST":
            return web.json_response({"id": "g1"}, status=201)
        if request.method == "PATCH":
            return web.Response(status=204)  # Graph sends no body here
        return web.json_response({"value": []})

    async def go():
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", answer)
        async with TestServer(app) as server:
            monkeypatch.setattr(graph, "GRAPH", str(server.make_url("/v1.0")))
            credential = Credential()
            client = graph.HttpGraph(credential)
            answers = [await client.get("/groups?$top=1"), await client.post("/groups", {"displayName": "Phoenix"}),
                       await client.patch("/groups/g1", {"description": "x"})]
            await client.close()
            return answers, credential.closed

    answers, closed = asyncio.run(go())
    assert answers == [(200, {"value": []}), (201, {"id": "g1"}), (204, {})] and closed
    assert seen == [("GET", "/v1.0/groups?$top=1", "Bearer app-token", ""),
                    ("POST", "/v1.0/groups", "Bearer app-token", '{"displayName": "Phoenix"}'),
                    ("PATCH", "/v1.0/groups/g1", "Bearer app-token", '{"description": "x"}')]
