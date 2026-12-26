"""The page a Microsoft 365 admin lands on after accepting the consent links that
`deploy.sh` prints (quickstart §3). Without a reply address, Entra shows an error page
even when consent worked, which is confusing on a first setup.

It shows only whether consent was given, and the error code if not: nothing from the
request is echoed as HTML, and it reads or changes nothing.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping

from aiohttp import web

PATH = "/setup/consented"  # scripts/setup_apps.py registers it as each app's reply address
_NOT_CODE = re.compile(r"[^A-Za-z0-9_.\-]")


def consent_message(query: Mapping[str, str]) -> tuple[int, str]:
    if query.get("admin_consent", "").lower() == "true":
        return 200, ("Done: Miles's permissions are granted in this Microsoft 365 tenant. "
                     "You can close this page and open the next link, if any.")
    code = _NOT_CODE.sub("", query.get("error", ""))[:60] or "unknown"
    return 400, (f"Consent was not given ({code}). Sign in as a Global Administrator or Privileged Role "
                 "Administrator of the Microsoft 365 tenant, open the link again and accept.")


async def consented(request: web.Request) -> web.Response:
    status, text = consent_message(request.query)
    body = f"<!doctype html><meta charset=utf-8><title>Miles setup</title><p>{html.escape(text)}</p>"
    return web.Response(status=status, text=body, content_type="text/html")
