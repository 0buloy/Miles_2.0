"""Calls from Miles's own Azure identities (CHK-10, CHK-25, R-24): the scheduler's job calls
and the Miles service's site-grant calls. Tokens come from the Azure tenant."""

import asyncio
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from miles_service import jobs, service_auth
from miles_service.service_auth import CallerPolicy, ServiceAuthError

AZURE = "44444444-4444-4444-4444-444444444444"
M365 = "22222222-2222-2222-2222-222222222222"
APP = "55555555-5555-5555-5555-555555555555"
CALLER = "66666666-6666-6666-6666-666666666666"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
POLICY = CallerPolicy.for_app(AZURE, f"api://{APP}", [CALLER])


def resolve(_token):
    return KEY.public_key()


def token(key=KEY, algorithm="RS256", **overrides):
    now = int(time.time())
    claims = {"iss": f"https://sts.windows.net/{AZURE}/", "aud": f"api://{APP}", "tid": AZURE,
              "oid": CALLER, "iat": now, "nbf": now, "exp": now + 600}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm=algorithm)


def refused(tok, policy=POLICY, resolver=resolve):
    with pytest.raises(ServiceAuthError) as error:
        service_auth.verify(tok, policy, resolver)
    return error.value.status


def test_accepts_the_caller_identity_with_either_issuer_and_audience_form():
    assert service_auth.verify(token(), POLICY, resolve)["oid"] == CALLER
    assert service_auth.verify(token(iss=f"https://login.microsoftonline.com/{AZURE}/v2.0"), POLICY, resolve)
    assert service_auth.verify(token(aud=APP), POLICY, resolve)


@pytest.mark.parametrize("overrides", [
    {"iss": f"https://sts.windows.net/{M365}/"},       # issued by the other tenant
    {"tid": M365},                                    # right issuer, other tenant inside
    {"aud": "api://another-app"},                     # meant for another service
    {"exp": int(time.time()) - 3600},                 # expired
    {"nbf": int(time.time()) + 3600},                 # not valid yet
    {"exp": None},                                    # no expiry
    {"oid": None},                                    # no identity
])
def test_refuses_tokens_that_break_a_rule(overrides):
    assert refused(token(**overrides)) == 401


def test_refuses_another_identity_of_the_same_tenant():
    assert refused(token(oid="77777777-7777-7777-7777-777777777777")) == 403


def test_refuses_a_token_from_a_microsoft_365_identity():
    """A user or app token from the Microsoft 365 tenant can't run jobs or grant sites."""
    assert refused(token(iss=f"https://sts.windows.net/{M365}/", tid=M365)) == 401


def test_refuses_other_signatures_and_algorithms():
    assert refused(token(key=OTHER_KEY)) == 401
    assert refused(token(key="a-shared-secret-that-is-long-enough-for-hs256", algorithm="HS256")) == 401
    assert refused(jwt.encode({"oid": CALLER}, None, algorithm="none")) == 401
    assert refused("not-a-token") == 401


def test_refuses_when_the_keys_cannot_be_fetched():
    def broken(_token):
        raise OSError("keys endpoint down")

    assert refused(token(), resolver=broken) == 401


def test_a_policy_with_a_missing_part_refuses_everything():
    assert refused(token(), policy=CallerPolicy.for_app(AZURE, APP, [])) == 503
    assert refused(token(), policy=CallerPolicy.for_app(AZURE, "", [CALLER])) == 503
    assert refused(token(), policy=CallerPolicy.for_app("", APP, [CALLER])) == 503


def test_authorize_needs_a_bearer_header():
    with pytest.raises(ServiceAuthError) as error:
        asyncio.run(service_auth.authorize({}, POLICY, resolve))
    assert error.value.status == 401
    claims = asyncio.run(service_auth.authorize({"Authorization": f"Bearer {token()}"}, POLICY, resolve))
    assert claims["oid"] == CALLER


def test_jobs_accept_only_the_scheduler_identity_from_the_azure_tenant():
    settings = SimpleNamespace(m365_tenant_id=M365, azure_tenant_id=AZURE, job_audience=f"api://{APP}",
                               bot_app_id=APP, job_caller_object_id=CALLER)
    policy = jobs.caller_policy(settings)
    assert policy.tenant_id == AZURE
    assert service_auth.verify(token(), policy, resolve)["oid"] == CALLER
    assert refused(token(iss=f"https://sts.windows.net/{M365}/", tid=M365), policy=policy) == 401


def test_jobs_fall_back_to_the_bot_app_and_one_tenant():
    settings = SimpleNamespace(m365_tenant_id=AZURE, azure_tenant_id="", job_audience="",
                               bot_app_id=APP, job_caller_object_id=CALLER)
    policy = jobs.caller_policy(settings)
    assert (policy.tenant_id, policy.audiences) == (AZURE, frozenset({f"api://{APP}", APP}))
