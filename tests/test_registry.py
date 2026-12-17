"""The registry injects the caller and enforces project and role on every call (FR-PLT-004, EV-ACC-07 offline)."""

import asyncio
import json

from conftest import make_caller
from miles_service.identity import Role
from miles_service.tools import READ_ONLY_TOOLS, ToolContext, ToolRegistry


async def ok_executor(args, ctx):
    return {"ok": True, "caller": ctx.caller.user_oid}


def registry(tool_contracts):
    return ToolRegistry(tool_contracts, executors={name: ok_executor for name in tool_contracts})


def ctx(caller, project="phoenix", allowed=None):
    kwargs = {"allowed_tools": allowed} if allowed else {}
    return ToolContext(caller=caller, project_id=project, surface="personal", correlation_id="t", **kwargs)


GET_RECORDS = {"project_id": "phoenix", "codes": ["REQ-004"], "record_type": None, "text_filter": None, "include_links": False}


def run(coro):
    return asyncio.run(coro)


def test_member_can_read_own_project(tool_contracts, phoenix_member):
    result = run(registry(tool_contracts).execute("get_records", json.dumps(GET_RECORDS), ctx(phoenix_member)))
    assert result == {"ok": True, "caller": "aaaa"}


def test_model_cannot_switch_project(tool_contracts, phoenix_member):
    args = dict(GET_RECORDS, project_id="unicorn")
    result = run(registry(tool_contracts).execute("get_records", json.dumps(args), ctx(phoenix_member)))
    assert result["error"]["code"] == "access_denied"


def test_other_project_member_is_denied(tool_contracts):
    unicorn = make_caller({"unicorn": Role.MEMBER})
    result = run(registry(tool_contracts).execute("get_records", json.dumps(GET_RECORDS), ctx(unicorn)))
    assert result["error"]["code"] == "access_denied"


PROPOSAL = {
    "project_id": "phoenix", "kind": "ChangeImpact", "title": "t", "summary": "s",
    "source_evidence_codes": [], "matched_codes": [], "reverts_code": None,
    "operations": [{"op": "set_status", "ref": "REQ-004", "record_type": None,
                    "fields": [{"name": "status", "value": "Changed"}], "link": None, "planner": None,
                    "reason": "r", "source_evidence_codes": []}],
}


def test_member_cannot_propose_even_if_tool_offered(tool_contracts, phoenix_member):
    result = run(registry(tool_contracts).execute("propose_changes", json.dumps(PROPOSAL), ctx(phoenix_member)))
    assert result["error"]["code"] == "access_denied"


def test_tool_not_offered_this_turn_is_denied(tool_contracts, phoenix_pm):
    result = run(registry(tool_contracts).execute("propose_changes", json.dumps(PROPOSAL),
                                                  ctx(phoenix_pm, allowed=READ_ONLY_TOOLS)))
    assert result["error"]["code"] == "access_denied"


def test_invalid_arguments_are_rejected(tool_contracts, phoenix_pm):
    bad = dict(GET_RECORDS, codes=["DROP TABLE"])
    result = run(registry(tool_contracts).execute("get_records", json.dumps(bad), ctx(phoenix_pm)))
    assert result["error"]["code"] == "validation_error"


def test_shared_lessons_without_project_only_for_pms(tool_contracts, phoenix_pm, phoenix_member):
    args = {"project_id": None, "product_tag": None, "phase_tag": None, "issue_type_tag": None, "query": "identity", "top": None}
    assert run(registry(tool_contracts).execute("find_lessons", json.dumps(args), ctx(phoenix_pm, project=None)))["ok"]
    for caller in (phoenix_member, make_caller()):
        denied = run(registry(tool_contracts).execute("find_lessons", json.dumps(args), ctx(caller, project=None)))
        assert denied["error"]["code"] == "access_denied"


def test_unbuilt_executor_reports_unavailable(tool_contracts, phoenix_pm):
    result = run(ToolRegistry(tool_contracts).execute("get_records", json.dumps(GET_RECORDS), ctx(phoenix_pm)))
    assert result["error"]["code"] == "unavailable"
