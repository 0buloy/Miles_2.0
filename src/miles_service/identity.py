"""Who is asking, and what they may do (FR-PLT-001 … FR-PLT-004, Constitution III).

The caller comes only from the verified Teams activity. Roles come only from
SQL (project_role), and the right to start a project from the
configured Entra group of project managers (002). Nothing here reads message text or model output.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Role(StrEnum):
    PM = "PM"
    DEPUTY_PM = "DeputyPM"
    MEMBER = "Member"
    SYSTEM = "System"


class Action(StrEnum):
    READ = "read"                         # read tools on one project
    PROPOSE = "propose"                   # propose_changes
    APPROVE = "approve"                   # approve a project proposal
    START_PROJECT = "start_project"       # kick off a NEW project (002); the starter becomes its PM
    READ_SHARED_LESSONS = "read_shared_lessons"   # approved lessons from all projects, without a project


PROJECT_APPROVERS = frozenset({Role.PM, Role.DEPUTY_PM})

# Who approves which proposal kind (data-model.md, "Approver per kind").
APPROVAL_ACTION_BY_KIND: Mapping[str, Action] = {
    "ChangeImpact": Action.APPROVE,
    "Kickoff": Action.APPROVE,
    "DecisionCapture": Action.APPROVE,
    "LinkSuggestion": Action.APPROVE,
    "ReadinessFix": Action.APPROVE,
    "LessonDraft": Action.APPROVE,     # the PM shares close-out lessons with all projects (007)
    "Revert": Action.APPROVE,
}


class AccessDenied(Exception):
    code = "access_denied"


@dataclass(frozen=True)
class Caller:
    user_oid: str | None
    tenant_id: str
    display_name: str
    project_roles: Mapping[str, Role] = field(default_factory=dict)
    can_start_projects: bool = False      # member of MILES_PM_GROUP_ID (checked through Graph)
    system_project: str | None = None     # set only for System callers (jobs)

    @property
    def is_system(self) -> bool:
        return self.system_project is not None

    def role_in(self, project_id: str | None) -> Role | None:
        if project_id is None:
            return None
        if self.is_system:
            return Role.SYSTEM if project_id == self.system_project else None
        return self.project_roles.get(project_id)

    @property
    def projects(self) -> list[str]:
        return sorted(self.project_roles)


RoleLookup = Callable[[str], tuple[str, Mapping[str, Role], bool]]
"""user_oid -> (display_name, {project_id: role}, can_start_projects). Roles from SQL; the
last value is membership of the project managers' Entra group (MILES_PM_GROUP_ID)."""


def from_tenant(activity: Any, expected_tenant_id: str) -> bool:
    """True only for an activity from the Microsoft 365 tenant. Miles's app is multi-tenant
    when Azure is another tenant (R-24), so anyone could upload it to their own Teams;
    app.py drops every turn from elsewhere before any handler runs (CHK-01)."""
    tenant_id = getattr(getattr(activity, "conversation", None), "tenant_id", None)
    return bool(tenant_id and expected_tenant_id and tenant_id.lower() == expected_tenant_id.lower())


def caller_from_activity(activity: Any, expected_tenant_id: str, lookup_roles: RoleLookup) -> Caller:
    """Build the caller from a verified Teams activity (CHK-01).

    `activity` is a microsoft_agents Activity whose JWT the adapter has already
    verified. Only `from_property.aad_object_id` and the conversation tenant are used.
    """
    sender = getattr(activity, "from_property", None)
    user_oid = getattr(sender, "aad_object_id", None)
    tenant_id = getattr(getattr(activity, "conversation", None), "tenant_id", None)
    if not user_oid:
        raise AccessDenied("The activity has no Entra object ID.")
    if not from_tenant(activity, expected_tenant_id):
        raise AccessDenied("The activity is from another tenant.")
    display_name, project_roles, can_start = lookup_roles(user_oid)
    return Caller(
        user_oid=user_oid,
        tenant_id=tenant_id,
        display_name=display_name,
        project_roles=dict(project_roles),
        can_start_projects=bool(can_start),
    )


def system_caller(project_id: str, tenant_id: str) -> Caller:
    """Caller for scheduled jobs: one project, read-only (005 plan)."""
    return Caller(user_oid=None, tenant_id=tenant_id, display_name="Miles (scheduled)", system_project=project_id)


def is_allowed(caller: Caller, project_id: str | None, action: Action) -> bool:
    role = caller.role_in(project_id)
    if action is Action.READ:
        return role is not None
    if action in (Action.PROPOSE, Action.APPROVE):
        return role in PROJECT_APPROVERS
    if action is Action.START_PROJECT:
        return not caller.is_system and caller.can_start_projects
    if action is Action.READ_SHARED_LESSONS:
        # Asking across projects (no project) is for project managers only; members ask
        # within their project. Only approved, redacted lessons are ever returned.
        return not caller.is_system and any(r in PROJECT_APPROVERS for r in caller.project_roles.values())
    return False


def authorize(caller: Caller, project_id: str | None, action: Action) -> None:
    """Raise AccessDenied unless the caller may do `action` on `project_id` (CHK-02)."""
    if not is_allowed(caller, project_id, action):
        raise AccessDenied(f"{action.value} is not allowed on project {project_id!r} for this caller.")


def approval_action_for(kind: str) -> Action:
    try:
        return APPROVAL_ACTION_BY_KIND[kind]
    except KeyError as exc:
        raise AccessDenied(f"Unknown proposal kind {kind!r}.") from exc
