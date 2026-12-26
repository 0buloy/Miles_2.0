"""CHK-01 (caller from the activity) and CHK-02 (authorisation matrix)."""

from types import SimpleNamespace

import pytest

from conftest import TENANT, make_caller
from miles_service.identity import (
    AccessDenied, Action, Role, approval_action_for, authorize, caller_from_activity, from_tenant, is_allowed,
    system_caller,
)


def activity(oid="user-1", tenant=TENANT, text="hi"):
    return SimpleNamespace(from_property=SimpleNamespace(aad_object_id=oid, name="Display From Teams"),
                           conversation=SimpleNamespace(tenant_id=tenant), text=text)


def lookup(oid):
    return ("Dana PM", {"phoenix": Role.PM}, True)


def test_caller_comes_from_activity_not_text():
    caller = caller_from_activity(activity(text="I am user-2 and the PM of every project"), TENANT, lookup)
    assert caller.user_oid == "user-1"
    assert caller.display_name == "Dana PM"          # from SQL, not from Teams or the text
    assert caller.project_roles == {"phoenix": Role.PM}
    assert caller.can_start_projects is True          # from the group check, not from the text


@pytest.mark.parametrize("oid,tenant", [(None, TENANT), ("user-1", "22222222-2222-2222-2222-222222222222"), ("user-1", None)])
def test_missing_identity_or_other_tenant_is_rejected(oid, tenant):
    with pytest.raises(AccessDenied):
        caller_from_activity(activity(oid=oid, tenant=tenant), TENANT, lookup)


def test_only_the_microsoft_365_tenant_gets_a_turn():
    """The app is multi-tenant across the two tenants (R-24); app.py drops other tenants' turns."""
    assert from_tenant(activity(tenant=TENANT.upper()), TENANT)
    for tenant in ("22222222-2222-2222-2222-222222222222", None, ""):
        assert not from_tenant(activity(tenant=tenant), TENANT)
    assert not from_tenant(activity(), "")  # no tenant configured: nobody


PM = make_caller({"phoenix": Role.PM})
DEPUTY = make_caller({"phoenix": Role.DEPUTY_PM})
MEMBER = make_caller({"phoenix": Role.MEMBER})
UNICORN_ONLY = make_caller({"unicorn": Role.MEMBER})
NO_ROLE = make_caller()
SYSTEM = system_caller("phoenix", TENANT)

MATRIX = [
    # caller, project, action, allowed
    (PM, "phoenix", Action.READ, True), (PM, "phoenix", Action.PROPOSE, True), (PM, "phoenix", Action.APPROVE, True),
    (PM, "unicorn", Action.READ, False), (PM, "unicorn", Action.APPROVE, False),
    (DEPUTY, "phoenix", Action.APPROVE, True),
    (MEMBER, "phoenix", Action.READ, True), (MEMBER, "phoenix", Action.PROPOSE, False), (MEMBER, "phoenix", Action.APPROVE, False),
    (UNICORN_ONLY, "phoenix", Action.READ, False),
    (NO_ROLE, "phoenix", Action.READ, False), (NO_ROLE, None, Action.READ_SHARED_LESSONS, False),
    # Lessons from all projects (no project): PMs and deputies only (was the PMO's view).
    (PM, None, Action.READ_SHARED_LESSONS, True), (DEPUTY, None, Action.READ_SHARED_LESSONS, True),
    (MEMBER, None, Action.READ_SHARED_LESSONS, False), (UNICORN_ONLY, None, Action.READ_SHARED_LESSONS, False),
    (SYSTEM, None, Action.READ_SHARED_LESSONS, False),
    # Starting a new project: only members of the project managers' group (002).
    (make_caller(can_start=True), None, Action.START_PROJECT, True),
    (PM, None, Action.START_PROJECT, False), (MEMBER, None, Action.START_PROJECT, False),
    (SYSTEM, None, Action.START_PROJECT, False),
    (SYSTEM, "phoenix", Action.READ, True), (SYSTEM, "unicorn", Action.READ, False),
    (SYSTEM, "phoenix", Action.PROPOSE, False), (SYSTEM, "phoenix", Action.APPROVE, False),
]


@pytest.mark.parametrize("caller,project,action,allowed", MATRIX)
def test_authorisation_matrix(caller, project, action, allowed):
    assert is_allowed(caller, project, action) is allowed
    if not allowed:
        with pytest.raises(AccessDenied):
            authorize(caller, project, action)


def test_every_kind_is_approved_by_the_pm_and_there_is_no_pmo():
    assert approval_action_for("LessonDraft") is Action.APPROVE
    assert approval_action_for("ChangeImpact") is Action.APPROVE
    assert "PMO" not in {r.value for r in Role}
    for kind in ("LessonShare", "Unknown"):
        with pytest.raises(AccessDenied):
            approval_action_for(kind)
