"""GET /healthz on both web apps: "ok" and the version that runs. infra/deploy.sh waits for its own."""

from __future__ import annotations

from aiohttp import web

from .config import REPO_ROOT

PATH = "/healthz"
_BUILD = REPO_ROOT / "build.txt"  # deploy.sh puts it in the package: the commit and the time
VERSION = _BUILD.read_text(encoding="utf-8").strip() if _BUILD.exists() else "dev"


async def health(_: web.Request) -> web.Response:
    return web.Response(text=f"ok {VERSION}")
