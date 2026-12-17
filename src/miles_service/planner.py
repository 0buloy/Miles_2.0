"""Planner through Microsoft Graph with the app identity (FR-PLT-012, Constitution I).

Reads task state live; writes only titles, buckets and the Why note, and only
from approvals.apply(). Never status, dates or assignees.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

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


class PlannerClient:
    """Thin wrapper over msgraph-sdk. Task T017."""

    async def list_plan_tasks(self, plan_id: str) -> list[PlannerTaskState]:
        raise NotImplementedError("T017: list plan tasks")

    async def get_states(self, planner_task_ids: list[str]) -> dict[str, PlannerTaskState]:
        raise NotImplementedError("T017: read live task states")

    async def get_task(self, planner_task_id: str) -> PlannerTaskState | None:
        """GET /planner/tasks/{id}: None if deleted. Used for linked tasks missing from the plan
        list, to tell "moved to another plan" from "deleted" (FR-ALR-006)."""
        raise NotImplementedError("T801: single task read")

    async def create_task(self, plan_id: str, bucket: str, title: str, why_note: str) -> str:
        """Create a task and set its description; returns the Planner task ID. Only from approvals.apply()."""
        raise NotImplementedError("T205: create task with Why note")

    async def set_why_note(self, planner_task_id: str, why_note: str) -> None:
        """Replace the Miles block at the top of the description, keeping the rest. Only from approvals.apply()."""
        raise NotImplementedError("T205: update Why note")


async def sync_project(project_id: str) -> dict[str, int]:
    """Upsert task rows, refresh title_cache, flag deleted tasks (T017). Then, for linked
    tasks only, compare with task_watch, record planner_change rows and queue alerts with
    change_watch (T801–T803, 008). Returns counts."""
    raise NotImplementedError("T017: planner sync")
