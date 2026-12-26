"""Scheduled jobs, triggered by the Logic App through /api/jobs/{name} (000 plan)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .service_auth import CallerPolicy

JOBS = ("intake-poll", "planner-sync", "ingest", "digest", "expire")


def caller_policy(settings: Any) -> CallerPolicy:
    """Only the scheduler's managed identity may run a job (CHK-10). Its token comes from
    the Azure tenant, where the identity lives, even when Teams and Planner are in another
    tenant (R-24); its audience is the bot app (`api://<bot app id>`)."""
    return CallerPolicy.for_app(
        settings.azure_tenant_id or settings.m365_tenant_id,
        settings.job_audience or settings.bot_app_id,
        [settings.job_caller_object_id],
    )


def digest_due(local_now: datetime, last_sent: datetime | None, weekday: int = 0, hour: int = 8) -> bool:
    """True in the PM's local digest hour (default Monday 08:00–08:59) if not yet sent this week (FR-DIG-001)."""
    if local_now.weekday() != weekday or local_now.hour != hour:
        return False
    if last_sent is None:
        return True
    return local_now.isocalendar()[:2] != last_sent.isocalendar()[:2]


async def run_job(name: str) -> dict[str, int]:
    """Dispatch: intake.poll_once, planner.sync_project (all projects, including 008 change
    detection and alert cards, then approvals.finish for kickoffs with open file steps),
    ingest.run, digest (005 + 003 heads-up), approvals.expire_due, and in expire also
    BackgroundReplies.close_stale (turns cut off by a restart) and deleting agent_turn rows
    older than 7 days (FR-PLT-021). Planner jobs load a PlanScope from SQL first (FR-PLT-022).
    Tasks T017, T018, T022, T501, T307, T803, T216, T035, T037."""
    if name not in JOBS:
        raise KeyError(name)
    raise NotImplementedError(f"job {name}")
