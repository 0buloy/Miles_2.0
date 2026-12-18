"""Every Planner call is limited to the plans Miles manages (FR-PLT-022, R-22, CHK-30)."""

import asyncio
import re
from datetime import date
from pathlib import Path

import pytest

from miles_service.planner import PlanAccessDenied, PlanGuard, PlannerClient, PlannerTaskState, PlanScope
from miles_service.workspace import WorkspaceClient

SRC = Path(__file__).resolve().parents[1] / "src" / "miles_service"


def state(task_id="t1", plan_id="plan-phoenix"):
    return PlannerTaskState(task_id, "etag", plan_id, "Title", 0, date(2027, 1, 15), None, 1, "https://x")


def guard():
    return PlanGuard(PlanScope(plan_ids={"plan-phoenix"}, task_ids={"t1", "t-moved"}))


def run(coro):
    return asyncio.run(coro)


def test_other_plans_are_refused_before_any_graph_call():
    client = PlannerClient(guard())
    with pytest.raises(PlanAccessDenied):
        run(client.list_plan_tasks("plan-hr-salaries"))
    with pytest.raises(PlanAccessDenied):
        run(client.create_task("plan-hr-salaries", "To do", "x", "Why: x"))
    with pytest.raises(PlanAccessDenied):
        run(client.get_task("t-unknown"))


def test_managed_plans_pass_the_guard():
    client = PlannerClient(guard())
    with pytest.raises(NotImplementedError):          # reaches the (stubbed) Graph call
        run(client.list_plan_tasks("plan-phoenix"))
    with pytest.raises(NotImplementedError):          # a linked task moved away may still be read once
        run(client.get_task("t-moved"))


def test_a_known_task_moved_to_another_plan_cannot_be_written():
    client = PlannerClient(guard())
    with pytest.raises(PlanAccessDenied):
        run(client.set_why_note(state("t-moved", "plan-elsewhere"), "Why: x"))
    with pytest.raises(NotImplementedError):
        run(client.set_why_note(state("t1"), "Why: x"))


def test_kickoff_adopts_only_the_plan_it_created():
    g = guard()
    workspace = WorkspaceClient(g)
    with pytest.raises(PlanAccessDenied):
        run(workspace.create_bucket("plan-unicorn", "Build", " !"))
    g.adopt_created_plan("plan-unicorn")
    with pytest.raises(NotImplementedError):
        run(workspace.create_bucket("plan-unicorn", "Build", " !"))
    with pytest.raises(PlanAccessDenied):
        run(workspace.delete_plan("plan-hr-salaries"))


def test_denials_are_logged_as_security_events(caplog):
    with pytest.raises(PlanAccessDenied):
        guard().plan("plan-hr-salaries", "list_tasks")
    record = next(r for r in caplog.records if r.getMessage() == "planner_scope_denied")
    assert record.security_event is True and record.object_id == "plan-hr-salaries"


def test_only_planner_and_workspace_modules_call_planner():
    """Planner Graph calls live in two guarded modules only."""
    pattern = re.compile(r"/planner/|\.planner\.")
    offenders = [p.name for p in SRC.rglob("*.py")
                 if p.name not in {"planner.py", "workspace.py"} and pattern.search(p.read_text(encoding="utf-8"))]
    assert offenders == []
