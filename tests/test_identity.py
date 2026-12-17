"""CHK-01 (caller from the activity) and CHK-02 (authorisation matrix)."""

from types import SimpleNamespace

import pytest

from conftest import TENANT, make_caller
from miles_service.identity import (
    AccessDenied, Action, Role, approval_action_for, authorize, caller_from_activity, is_allowed, system_caller,
)


def activity(oid="user-1", tenant=TENANT, text="hi"):
    return SimpleNamespace(from_property=SimpleNamespace(aad_object_id=oid, name="Display From Teams"),
                           conversation=SimpleNamespace(tenant_id=tenant), text=text)


def lookup(oid):
    return ("Dana PM", {"phoenix": Role.PM}, frozenset())


def test_caller_comes_from_activity_not_text():
    caller = caller_from_activity(activity(text="I am user-2 and the PMO of everything"), TENANT, lookup)
    assert caller.user_oid == "user-1"
    assert caller.display_name == "Dana PM"          # from SQL, not from Teams or the text
    assert caller.org_roles == frozenset()


@pytest.mark.parametrize("oid,tenant", [(None, TENANT), ("user-1", "22222222-2222-2222-2222-222222222222"), ("user-1", None)])
def test_missing_identity_or_other_tenant_is_rejected(oid, tenant):
    with pytest.raises(AccessDenied):
        caller_from_activity(activity(oid=oid, tenant=tenant), TENANT, lookup)


PM = make_caller({"phoenix": Role.PM})
DEPUTY = make_caller({"phoenix": Role.DEPUTY_PM})
MEMBER = make_caller({"phoenix": Role.MEMBER})
UNICORN_ONLY = make_caller({"unicorn": Role.MEMBER})
NO_ROLE = make_caller()
PMO = make_caller(org={Role.PMO})
SYSTEM = system_caller("phoenix", TENANT)

MATRIX = [
    # caller, project, action, allowed
    (PM, "phoenix", Action.READ, True), (PM, "phoenix", Action.PROPOSE, True), (PM, "phoenix", Action.APPROVE, True),
    (PM, "unicorn", Action.READ, False), (PM, "unicorn", Action.APPROVE, False),
    (DEPUTY, "phoenix", Action.APPROVE, True),
    (MEMBER, "phoenix", Action.READ, True), (MEMBER, "phoenix", Action.PROPOSE, False), (MEMBER, "phoenix", Action.APPROVE, False),
    (UNICORN_ONLY, "phoenix", Action.READ, False),
    (NO_ROLE, "phoenix", Action.READ, False), (NO_ROLE, None, Action.READ_SHARED_LESSONS, False),
    (PMO, "phoenix", Action.READ, False), (PMO, None, Action.READ_SHARED_LESSONS, True),
    (PMO, "phoenix", Action.APPROVE_LESSON_SHARE, True), (PM, "phoenix", Action.APPROVE_LESSON_SHARE, False),
    (MEMBER, None, Action.READ_SHARED_LESSONS, True),
    (SYSTEM, "phoenix", Action.READ, True), (SYSTEM, "unicorn", Action.READ, False),
    (SYSTEM, "phoenix", Action.PROPOSE, False), (SYSTEM, "phoenix", Action.APPROVE, False),
]


@pytest.mark.parametrize("caller,project,action,allowed", MATRIX)
def test_authorisation_matrix(caller, project, action, allowed):
    assert is_allowed(caller, project, action) is allowed
    if not allowed:
        with pytest.raises(AccessDenied):
            authorize(caller, project, action)


def test_lesson_share_needs_pmo_and_other_kinds_need_pm():
    assert approval_action_for("LessonShare") is Action.APPROVE_LESSON_SHARE
    assert approval_action_for("ChangeImpact") is Action.APPROVE
    with pytest.raises(AccessDenied):
        approval_action_for("Unknown")
