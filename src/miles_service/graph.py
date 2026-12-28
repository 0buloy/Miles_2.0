"""Microsoft Graph over plain HTTP, with app tokens for the Microsoft 365 tenant.

Miles needs only a few dozen calls, written as in Microsoft's documentation. Microsoft's
Python library for it (`msgraph-sdk`) would double what a deploy uploads and every start
unpacks, so it isn't used.
"""

from __future__ import annotations

from typing import Any, Protocol

import aiohttp

GRAPH = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"


class Graph(Protocol):
    async def get(self, path: str) -> tuple[int, dict[str, Any]]: ...
    async def post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]: ...
    async def patch(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]: ...


class HttpGraph:
    """`credential` is `credentials.app_credential()`, or the site-grant app's own."""

    def __init__(self, credential: Any) -> None:
        self._credential = credential
        self._session: Any = None

    async def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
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
