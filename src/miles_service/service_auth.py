"""Calls from Miles's own Azure identities, checked in code (CHK-10, CHK-25, research R-24).

Two kinds of caller are not people: the scheduler Logic Apps (`/api/jobs/*`) and the
Miles service calling the site-grant service. Each sends an Entra access token for its
user-assigned managed identity. Those identities live in the **Azure** tenant, so the
token is issued by the Azure tenant, not the Microsoft 365 tenant; with one tenant the two
are the same.

A call is accepted only if its token:
- is signed with that tenant's keys (RS256 only),
- names that tenant as issuer (v1 `https://sts.windows.net/<tid>/` or
  v2 `https://login.microsoftonline.com/<tid>/v2.0`) and in `tid`,
- is for this service (`api://<app id>` or the bare app ID),
- is current (`exp`, `nbf`, one minute's leeway),
- and comes from an allowed identity (`oid`).

Anything else is refused, and a policy with a missing part refuses everything.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import jwt

LEEWAY_SECONDS = 60
KEYS_URL = "https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys"

KeyResolver = Callable[[str], Any]  # token -> the public key that signed it


class ServiceAuthError(Exception):
    def __init__(self, status: int, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


@dataclass(frozen=True)
class CallerPolicy:
    tenant_id: str                     # the Azure tenant that issues the caller's token
    audiences: frozenset[str]          # this service's audience, both forms
    allowed_object_ids: frozenset[str]  # managed identities allowed to call

    @classmethod
    def for_app(cls, tenant_id: str, app_id_or_uri: str, allowed: Iterable[str]) -> "CallerPolicy":
        """Accept `api://<app id>` and the bare app ID, whichever form the caller asked for."""
        value = (app_id_or_uri or "").strip()
        app_id = value[len("api://"):] if value.lower().startswith("api://") else value
        audiences = frozenset({f"api://{app_id}", app_id}) if app_id else frozenset()
        return cls(
            tenant_id=(tenant_id or "").strip().lower(),
            audiences=audiences,
            allowed_object_ids=frozenset(o.strip().lower() for o in allowed if o and o.strip()),
        )

    @property
    def complete(self) -> bool:
        return bool(self.tenant_id and self.audiences and self.allowed_object_ids)


def issuers(tenant_id: str) -> list[str]:
    return [f"https://sts.windows.net/{tenant_id}/", f"https://login.microsoftonline.com/{tenant_id}/v2.0"]


def bearer_token(headers: Mapping[str, str]) -> str:
    value = headers.get("Authorization", "") or headers.get("authorization", "")
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ServiceAuthError(401, "A bearer token is required.")
    return token.strip()


def jwks_resolver(tenant_id: str) -> KeyResolver:
    """Signing keys of the Azure tenant, cached (PyJWKClient)."""
    client = jwt.PyJWKClient(KEYS_URL.format(tenant=tenant_id), cache_keys=True)
    return lambda token: client.get_signing_key_from_jwt(token).key


def verify(token: str, policy: CallerPolicy, resolve_key: KeyResolver) -> dict[str, Any]:
    """The token's claims if every rule above holds; ServiceAuthError (401/403/503) if not."""
    if not policy.complete:
        raise ServiceAuthError(503, "Caller check is not configured; refusing every call.")
    try:
        key = resolve_key(token)
    except Exception as exc:  # unknown key, malformed token, keys endpoint down
        raise ServiceAuthError(401, "The token's signing key is not trusted.") from exc
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=sorted(policy.audiences),
            issuer=issuers(policy.tenant_id),
            leeway=LEEWAY_SECONDS,
            options={"require": ["exp", "iss", "aud", "tid", "oid"]},
        )
    except jwt.InvalidTokenError as exc:
        raise ServiceAuthError(401, f"The token was refused: {type(exc).__name__}.") from exc
    if str(claims.get("tid", "")).lower() != policy.tenant_id:
        raise ServiceAuthError(401, "The token is from another tenant.")
    if str(claims.get("oid", "")).lower() not in policy.allowed_object_ids:
        raise ServiceAuthError(403, "This identity may not call this service.")
    return claims


async def authorize(headers: Mapping[str, str], policy: CallerPolicy, resolve_key: KeyResolver) -> dict[str, Any]:
    """`verify` for an incoming request, off the event loop (the keys may be fetched)."""
    token = bearer_token(headers)
    return await asyncio.to_thread(verify, token, policy, resolve_key)
