"""Planner change detection and alert rules (008-planner-alerts). Deterministic: no model.

The Planner sync (every 15 minutes) reads each linked task, compares it with the watch
state saved at the previous sync, and turns the differences into ChangeEvents. Events
that matter to a milestone or a link become Alerts; the rest are kept as info for the
change log. Planner stays the source of truth: the watch state is only used to see that
something changed, never to answer "what is the state now" (Constitution I, 1.2.0).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Literal

from .readiness import ReadinessResult, TaskLive

EventKind = Literal["DueMoved", "Completed", "Reopened", "BucketMoved", "PlanMoved", "Unassigned", "Deleted"]
Level = Literal["attention", "info"]

RAG_RANK = {"Green": 0, "Amber": 1, "Red": 2}


@dataclass(frozen=True)
class WatchState:
    """What the sync saw last time for one linked task (table task_watch)."""

    etag: str
    plan_id: str
    bucket_name: str | None
    due: date | None
    percent_complete: int
    assignee_count: int


@dataclass(frozen=True)
class ChangeEvent:
    task_code: str
    kind: EventKind
    old: str | None = None
    new: str | None = None

    @property
    def key(self) -> str:
        """Same change, same key: an event is never alerted twice (FR-ALR-005)."""
        return f"{self.task_code}|{self.kind}|{self.old}|{self.new}"


@dataclass(frozen=True)
class Alert:
    level: Level
    rule: str
    text: str
    codes: tuple[str, ...]
    keys: tuple[str, ...] = ()


def _d(value: date | None) -> str | None:
    return value.isoformat() if value else None


def detect(task_code: str, before: WatchState | None, after: WatchState | None, home_plan_id: str) -> list[ChangeEvent]:
    """Compare two sightings of one task (FR-ALR-002).

    before=None: first sighting, a baseline, no event. after=None: the task is gone from
    Planner (the caller has already checked it was not moved to another plan).
    """
    if before is None:
        return []
    if after is None:
        return [ChangeEvent(task_code, "Deleted")]
    if before.etag == after.etag:
        return []
    events: list[ChangeEvent] = []
    if after.plan_id != before.plan_id and after.plan_id != home_plan_id:
        events.append(ChangeEvent(task_code, "PlanMoved", before.plan_id, after.plan_id))
    if after.due != before.due:
        events.append(ChangeEvent(task_code, "DueMoved", _d(before.due), _d(after.due)))
    if before.percent_complete < 100 <= after.percent_complete:
        events.append(ChangeEvent(task_code, "Completed"))
    elif before.percent_complete >= 100 > after.percent_complete:
        events.append(ChangeEvent(task_code, "Reopened"))
    if after.bucket_name != before.bucket_name:
        events.append(ChangeEvent(task_code, "BucketMoved", before.bucket_name, after.bucket_name))
    if before.assignee_count > 0 and after.assignee_count == 0:
        events.append(ChangeEvent(task_code, "Unassigned"))
    return events


def as_before(task: TaskLive, before: WatchState | None) -> TaskLive:
    """The task as it was at the previous sync, for the 'before' readiness run (FR-ALR-003)."""
    if before is None:
        return task
    return replace(task, due=before.due, percent_complete=before.percent_complete, deleted_in_planner=False)


def milestone_alert(code: str, name: str, before: ReadinessResult, after: ReadinessResult,
                    keys: tuple[str, ...] = ()) -> Alert | None:
    """Alert when a milestone's status gets worse, or recovers to Green (FR-ALR-004)."""
    if before.rag is None or after.rag is None or before.rag == after.rag:
        return None
    worse = RAG_RANK[after.rag] > RAG_RANK[before.rag]
    if not worse and after.rag != "Green":
        return Alert("info", "milestone_better", f"{code} {name}: {before.rag} → {after.rag}.", (code,), keys)
    reason_codes = tuple(c for r in after.reasons[:3] for c in r.codes)
    if worse:
        why = "; ".join(r.detail for r in after.reasons[:3])
        return Alert("attention", "milestone_worse", f"{code} {name}: {before.rag} → {after.rag}. {why}",
                     (code, *reason_codes), keys)
    return Alert("attention", "milestone_recovered", f"{code} {name} is back to Green.", (code,), keys)


@dataclass(frozen=True)
class TaskContext:
    title: str
    gating: bool                  # satisfies a gating prerequisite or is part of a milestone
    plan_name: str | None = None  # name of the plan it moved to, if known


def task_alerts(events: list[ChangeEvent], tasks: dict[str, TaskContext], alert_buckets: frozenset[str]) -> list[Alert]:
    """Alerts that do not depend on a milestone's status (FR-ALR-004, FR-ALR-006)."""
    alerts: list[Alert] = []
    buckets = {b.casefold() for b in alert_buckets}
    for event in events:
        ctx = tasks.get(event.task_code, TaskContext(title=event.task_code, gating=False))
        label = f"{event.task_code} {ctx.title}"
        keys = (event.key,)
        if event.kind == "Deleted":
            alerts.append(Alert("attention", "task_deleted", f"{label} was deleted in Planner but still has links.",
                                (event.task_code,), keys))
        elif event.kind == "PlanMoved":
            where = ctx.plan_name or "another plan"
            alerts.append(Alert("attention", "task_moved_plan", f"{label} was moved to {where}. Its links are kept.",
                                (event.task_code,), keys))
        elif event.kind == "Unassigned" and ctx.gating:
            alerts.append(Alert("attention", "task_unassigned", f"{label} no longer has anyone assigned.",
                                (event.task_code,), keys))
        elif event.kind == "BucketMoved" and (event.new or "").casefold() in buckets:
            alerts.append(Alert("attention", "task_in_alert_bucket", f"{label} was moved to '{event.new}'.",
                                (event.task_code,), keys))
        else:
            alerts.append(Alert("info", f"task_{event.kind.lower()}", f"{label}: {describe(event)}",
                                (event.task_code,), keys))
    return alerts


def describe(event: ChangeEvent) -> str:
    """Plain-English text for one event, as used on cards and in the change log."""
    match event.kind:
        case "DueMoved":
            return f"due date moved from {event.old or 'none'} to {event.new or 'none'}."
        case "Completed":
            return "completed."
        case "Reopened":
            return "reopened."
        case "BucketMoved":
            return f"moved from '{event.old}' to '{event.new}'."
        case "PlanMoved":
            return "moved to another plan."
        case "Unassigned":
            return "no longer has anyone assigned."
        case "Deleted":
            return "deleted in Planner."
    return event.kind


@dataclass
class Batch:
    send: bool
    attention: list[Alert] = field(default_factory=list)
    info: list[Alert] = field(default_factory=list)
    more: int = 0


def build_batch(alerts: list[Alert], already_alerted: set[str], max_items: int = 10) -> Batch:
    """One card per project: send only if there is something that needs attention (FR-ALR-005).

    Alerts whose every key was already alerted are dropped. Attention items come first;
    info items fill the card up to max_items; the rest is counted as "and N more".
    """
    fresh = [a for a in alerts if not a.keys or not set(a.keys) <= already_alerted]
    seen: set[str] = set()
    unique: list[Alert] = []
    for alert in fresh:
        if alert.text not in seen:
            seen.add(alert.text)
            unique.append(alert)
    attention = [a for a in unique if a.level == "attention"]
    info = [a for a in unique if a.level == "info"]
    if not attention:
        return Batch(send=False, info=info)
    shown_info = info[: max(0, max_items - len(attention))]
    shown_attention = attention[:max_items]
    more = len(unique) - len(shown_attention) - len(shown_info)
    return Batch(send=True, attention=shown_attention, info=shown_info, more=more)


def in_send_window(local_now: datetime, start_hour: int = 8, end_hour: int = 18,
                   muted_until: datetime | None = None) -> bool:
    """Alerts go out Monday–Friday in working hours; outside, they wait and merge (FR-ALR-005, FR-ALR-008)."""
    if muted_until is not None and local_now < muted_until:
        return False
    return local_now.weekday() < 5 and start_hour <= local_now.hour < end_hour
