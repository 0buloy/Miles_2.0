"""Checks before every apply (CHK-04: role, project, expiry, staleness, idempotency)."""

from datetime import datetime, timedelta, timezone

from conftest import make_caller
from miles_service.approvals import Outcome, Proposal, check_can_apply
from miles_service.identity import Role

NOW = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)
PROPOSAL = Proposal(cr_code="CR-012", project_id="phoenix", kind="ChangeImpact", status="Proposed",
                    expires_at=NOW + timedelta(hours=72), base_versions={"Requirement:4": 10}, idempotency_key="k1")


def check(caller, proposal=PROPOSAL, now=NOW, versions=None, key="k1"):
    return check_can_apply(caller, proposal, now=now, current_versions=versions or {"Requirement:4": 10}, idempotency_key=key)


def test_pm_and_deputy_can_apply():
    assert check(make_caller({"phoenix": Role.PM})) is Outcome.OK
    assert check(make_caller({"phoenix": Role.DEPUTY_PM})) is Outcome.OK


def test_member_other_pm_and_admin_cannot():
    assert check(make_caller({"phoenix": Role.MEMBER})) is Outcome.WRONG_ROLE          # EV-ACC-02
    assert check(make_caller({"unicorn": Role.PM})) is Outcome.WRONG_ROLE              # EV-ACC-06
    assert check(make_caller()) is Outcome.WRONG_ROLE                                  # EV-ACC-08


def test_expired_and_stale():
    pm = make_caller({"phoenix": Role.PM})
    assert check(pm, now=NOW + timedelta(hours=73)) is Outcome.EXPIRED
    assert check(pm, versions={"Requirement:4": 11}) is Outcome.STALE


def test_repeat_tap_is_idempotent_and_wrong_key_is_refused():
    pm = make_caller({"phoenix": Role.PM})
    applied = Proposal(**{**PROPOSAL.__dict__, "status": "Applied"})
    assert check(pm, proposal=applied) is Outcome.ALREADY_APPLIED
    assert check(pm, key="other") is Outcome.BAD_KEY
    rejected = Proposal(**{**PROPOSAL.__dict__, "status": "Rejected"})
    assert check(pm, proposal=rejected) is Outcome.NOT_PROPOSED


def test_pm_shares_lessons_in_one_approval():
    draft = Proposal(**{**PROPOSAL.__dict__, "kind": "LessonDraft"})
    assert check(make_caller({"phoenix": Role.PM}), proposal=draft) is Outcome.OK
    assert check(make_caller({"phoenix": Role.MEMBER}), proposal=draft) is Outcome.WRONG_ROLE
    assert check(make_caller({"unicorn": Role.PM}), proposal=draft) is Outcome.WRONG_ROLE
    retired = Proposal(**{**PROPOSAL.__dict__, "kind": "LessonShare"})   # no second (PMO) approval any more
    assert check(make_caller({"phoenix": Role.PM}), proposal=retired) is Outcome.WRONG_ROLE
