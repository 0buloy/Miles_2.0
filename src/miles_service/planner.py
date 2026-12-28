"""Planner through Microsoft Graph with the app identity (FR-PLT-012, Constitution I).

Reads task state live; writes only titles, buckets and the Why note, and only
from approvals.apply(). Never status, dates or assignees.

Graph has no way to limit an app to some plans: `Tasks.ReadWrite.All` reaches every plan
in the tenant (research R-22). So every Planner call, here and in workspace.py, first
passes `PlanGuard`, which allows only the plans Miles manages: the plan of each project in
SQL, and a plan Miles has just created at kickoff. Anything else is refused and logged as
a security event (FR-PLT-022, CHK-30).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date

log = logging.getLogger(__name__)

WHY_MARKER = "— added by Miles"


@dataclass(frozen=True)
class PlannerTaskState:
    planner_task_id: str
    etag: str                     # @odata.etag: changes on every update (008 change detection)
    plan_id: str
    title: str
    percent_complete: int
    due: date | None
    bucket: str | None
    assignee_count: int
    url: str


def format_why_note(primary: tuple[str, str], others: list[tuple[str, str, str | None]], cr_code: str) -> str:
    """The first lines of a Miles-created task's description (002 plan, CHK-18).

    primary: (code, title); others: (code, title, lesson_code or None).
    """
    lines = [f"Why: {primary[0]} {primary[1]}"]
    for code, title, lesson in others:
        lines.append(f"Also: {code} {title}" + (f" (from {lesson})" if lesson else ""))
    lines.append(f"{WHY_MARKER}, {cr_code}. Edit freely below this line.")
    return "\n".join(lines)


class PlanAccessDenied(PermissionError):
    """A Planner call outside the plans Miles manages. Never retried."""


@dataclass
class PlanScope:
    """What Miles may touch in Planner, loaded from SQL for each job or apply() run.

    plan_ids: `project.plan_id` of every project (Kickoff or Active).
    task_ids: `task.planner_task_id` of every task row, so a linked task that was moved
    to another plan can still be read once to report the move (FR-ALR-006).
    """
    plan_ids: set[str] = field(default_factory=set)
    task_ids: set[str] = field(default_factory=set)


class PlanGuard:
    """The one check in front of every Planner call (FR-PLT-022)."""

    def __init__(self, scope: PlanScope):
        self.scope = scope

    def _deny(self, what: str, ident: str, action: str) -> None:
        log.warning("planner_scope_denied", extra={"security_event": True, "object": what,
                                                    "object_id": ident, "action": action})
        raise PlanAccessDenied(f"{action} on {what} {ident} is outside the plans Miles manages")

    def plan(self, plan_id: str, action: str) -> None:
        """Plan-level reads and writes: list tasks, create buckets and tasks, tabs, delete."""
        if plan_id not in self.scope.plan_ids:
            self._deny("plan", plan_id, action)

    def read_task(self, planner_task_id: str) -> None:
        if planner_task_id not in self.scope.task_ids:
            self._deny("task", planner_task_id, "read")

    def write_task(self, state: PlannerTaskState, action: str) -> None:
        """A task write needs a task Miles knows that is still in a plan Miles manages."""
        if state.planner_task_id not in self.scope.task_ids:
            self._deny("task", state.planner_task_id, action)
        self.plan(state.plan_id, action)

    def adopt_created_plan(self, plan_id: str) -> None:
        """A plan Miles has just created in a project team it owns (kickoff, 002). It joins the
        scope for the rest of that apply() run; afterwards it is in SQL as project.plan_id."""
        self.scope.plan_ids.add(plan_id)

    def adopt_created_task(self, planner_task_id: str) -> None:
        self.scope.task_ids.add(planner_task_id)


class PlannerClient:
    """Planner calls over `graph.HttpGraph`. Task T017. Every method checks the guard first."""

    def __init__(self, guard: PlanGuard):
        self.guard = guard

    async def list_plan_tasks(self, plan_id: str) -> list[PlannerTaskState]:
        self.guard.plan(plan_id, "list_tasks")
        raise NotImplementedError("T017: list plan tasks")

    async def get_states(self, planner_task_ids: list[str]) -> dict[str, PlannerTaskState]:
        for task_id in planner_task_ids:
            self.guard.read_task(task_id)
        raise NotImplementedError("T017: read live task states")

    async def get_task(self, planner_task_id: str) -> PlannerTaskState | None:
        """GET /planner/tasks/{id}: None if deleted. Used for linked tasks missing from the plan
        list, to tell "moved to another plan" from "deleted" (FR-ALR-006)."""
        self.guard.read_task(planner_task_id)
        raise NotImplementedError("T801: single task read")

    async def create_task(self, plan_id: str, bucket: str, title: str, why_note: str) -> str:
        """Create a task and set its description; returns the Planner task ID. Only from
        approvals.apply(). The new ID is adopted into the guard's scope."""
        self.guard.plan(plan_id, "create_task")
        raise NotImplementedError("T205: create task with Why note")

    async def set_why_note(self, state: PlannerTaskState, why_note: str) -> None:
        """Replace the Miles block at the top of the description, keeping the rest. Only from
        approvals.apply(). Takes the live state so the guard sees the task's current plan."""
        self.guard.write_task(state, "set_why_note")
        raise NotImplementedError("T205: update Why note")


async def sync_project(project_id: str) -> dict[str, int]:
    """Upsert task rows, refresh title_cache, flag deleted tasks (T017). Then, for linked
    tasks only, compare with task_watch, record planner_change rows and queue alerts with
    change_watch (T801–T803, 008). Returns counts."""
    raise NotImplementedError("T017: planner sync")
