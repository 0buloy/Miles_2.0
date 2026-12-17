"""Milestone readiness rules (FR-RDY-003, CHK-15). Deterministic: no model involved.

Inputs come from db/queries/milestone_readiness.sql plus live Planner state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

from .config import ReadinessSettings

Rag = Literal["Green", "Amber", "Red"]
TaskStateName = Literal["done", "in_progress", "not_started", "overdue"]


@dataclass(frozen=True)
class TaskLive:
    code: str
    title: str
    percent_complete: int
    due: date | None
    deleted_in_planner: bool = False

    def state(self, today: date) -> TaskStateName:
        if self.percent_complete >= 100:
            return "done"
        if self.due is not None and self.due < today:
            return "overdue"
        return "not_started" if self.percent_complete == 0 else "in_progress"


@dataclass(frozen=True)
class GatingPrerequisite:
    code: str
    title: str
    waived: bool
    tasks: tuple[TaskLive, ...]


@dataclass(frozen=True)
class OpenRisk:
    code: str
    title: str
    score: int


@dataclass
class Reason:
    rule: str
    detail: str
    codes: list[str]


@dataclass
class ReadinessResult:
    rag: Rag | None
    reasons: list[Reason] = field(default_factory=list)
    items: list[dict] = field(default_factory=list)
    gaps: list[dict[str, str]] = field(default_factory=list)


def working_days_between(start: date, end: date) -> int:
    """Working days (Mon–Fri) from start (exclusive) to end (inclusive); negative if end < start."""
    if end == start:
        return 0
    step = 1 if end > start else -1
    days, current = 0, start
    while current != end:
        current += timedelta(days=step)
        if current.weekday() < 5:
            days += step
    return days


def _due_after(task: TaskLive, state: TaskStateName, milestone_due: date | None) -> bool:
    """An unfinished task planned to finish after its milestone (008: a moved due date)."""
    return state != "done" and milestone_due is not None and task.due is not None and task.due > milestone_due


def evaluate(
    *,
    today: date,
    milestone_due: date | None,
    prerequisites: list[GatingPrerequisite],
    part_of_tasks: list[TaskLive],
    open_risks: list[OpenRisk],
    settings: ReadinessSettings,
    planner_available: bool = True,
) -> ReadinessResult:
    if not planner_available:
        return ReadinessResult(rag=None, gaps=[{"kind": "planner_unavailable",
                                                "detail": "Planner could not be read, so no readiness status is given."}])
    red: list[Reason] = []
    amber: list[Reason] = []
    result = ReadinessResult(rag=None)

    soon = milestone_due is not None and 0 <= working_days_between(today, milestone_due) <= settings.soon_working_days
    passed = milestone_due is not None and milestone_due < today
    if milestone_due is None:
        result.gaps.append({"kind": "missing_document", "detail": "The milestone has no date in Planner; date rules were skipped."})

    for pre in prerequisites:
        live = [t for t in pre.tasks if not t.deleted_in_planner]
        if pre.waived:
            result.items.append({"code": pre.code, "type": "Prerequisite", "title": pre.title, "state": "waived"})
            continue
        if not live:
            red.append(Reason("prerequisite_without_task", f"{pre.code} has no task that satisfies it.", [pre.code]))
            result.items.append({"code": pre.code, "type": "Prerequisite", "title": pre.title, "state": "no_task"})
            result.gaps.append({"kind": "prerequisite_without_task", "detail": f"{pre.code} {pre.title} has no task."})
            continue
        states = [t.state(today) for t in live]
        for task, state in zip(live, states):
            result.items.append({"code": task.code, "type": "Task", "title": task.title, "state": state})
            if state == "overdue":
                red.append(Reason("task_overdue", f"{task.code} (for {pre.code}) is overdue.", [task.code, pre.code]))
            elif _due_after(task, state, milestone_due):
                red.append(Reason("task_due_after_milestone",
                                  f"{task.code} (for {pre.code}) is due after the milestone.", [task.code, pre.code]))
        if soon and any(s != "done" for s in states):
            amber.append(Reason("prerequisite_open_soon", f"{pre.code} is not met and the milestone is close.", [pre.code]))
        if any(t.deleted_in_planner for t in pre.tasks):
            amber.append(Reason("task_deleted", f"A task for {pre.code} was deleted in Planner.", [pre.code]))

    for task in part_of_tasks:
        if task.deleted_in_planner:
            amber.append(Reason("task_deleted", f"{task.code} was deleted in Planner.", [task.code]))
            continue
        state = task.state(today)
        result.items.append({"code": task.code, "type": "Task", "title": task.title, "state": state})
        if state == "overdue":
            red.append(Reason("task_overdue", f"{task.code} is overdue.", [task.code]))
        elif _due_after(task, state, milestone_due):
            red.append(Reason("task_due_after_milestone", f"{task.code} is due after the milestone.", [task.code]))
        elif soon and state == "not_started":
            amber.append(Reason("task_not_started_soon", f"{task.code} has not started and the milestone is close.", [task.code]))

    for risk in open_risks:
        result.items.append({"code": risk.code, "type": "Risk", "title": risk.title, "state": "open_risk"})
        if risk.score >= settings.red_risk_score:
            red.append(Reason("high_risk_open", f"{risk.code} is open with score {risk.score}.", [risk.code]))
        elif risk.score >= settings.amber_risk_score:
            amber.append(Reason("medium_risk_open", f"{risk.code} is open with score {risk.score}.", [risk.code]))

    all_done = all(i["state"] in ("done", "waived", "open_risk") for i in result.items)
    if passed and not all_done:
        red.append(Reason("milestone_passed", "The milestone date has passed and work is not complete.", []))

    if red:
        result.rag, result.reasons = "Red", red + amber
    elif amber:
        result.rag, result.reasons = "Amber", amber
    else:
        result.rag = "Green"
    return result
