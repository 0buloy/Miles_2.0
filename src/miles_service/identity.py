"""Who is asking, and what they may do (FR-PLT-001 … FR-PLT-004, Constitution III).

The caller comes only from the verified Teams activity. Roles come only from
SQL (project_role, org_role). Nothing here reads message text or model output.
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
    PMO = "PMO"
    SYSTEM = "System"


class Action(StrEnum):
    READ = "read"                         # read tools on one project
    PROPOSE = "propose"                   # propose_changes
    APPROVE = "approve"                   # approve a project proposal
    APPROVE_LESSON_SHARE = "approve_lesson_share"
    READ_SHARED_LESSONS = "read_shared_lessons"   # approved lessons without a project


PROJECT_APPROVERS = frozenset({Role.PM, Role.DEPUTY_PM})

# Who approves which proposal kind (data-model.md, "Approver per kind").
APPROVAL_ACTION_BY_KIND: Mapping[str, Action] = {
    "ChangeImpact": Action.APPROVE,
    "Kickoff": Action.APPROVE,
    "DecisionCapture": Action.APPROVE,
    "LinkSuggestion": Action.APPROVE,
    "ReadinessFix": Action.APPROVE,
    "LessonDraft": Action.APPROVE,
    "Revert": Action.APPROVE,
    "LessonShare": Action.APPROVE_LESSON_SHARE,
}


class AccessDenied(Exception):
    code = "access_denied"


@dataclass(frozen=True)
class Caller:
    user_oid: str | None
    tenant_id: str
    display_name: str
    project_roles: Mapping[str, Role] = field(default_factory=dict)
    org_roles: frozenset[Role] = frozenset()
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


RoleLookup = Callable[[str], tuple[str, Mapping[str, Role], frozenset[Role]]]
"""user_oid -> (display_name, {project_id: role}, org_roles). Backed by SQL."""


def caller_from_activity(activity: Any, expected_tenant_id: str, lookup_roles: RoleLookup) -> Caller:
    """Build the caller from a verified Teams activity (CHK-01).

    `activity` is a microsoft_agents Activity whose JWT the adapter has already
    verified. Only `from_property.aad_object_id` and the conversation tenant are used.
    """
    sender = getattr(activity, "from_property", None)
    user_oid = getattr(sender, "aad_object_id", None)
    conversation = getattr(activity, "conversation", None)
    tenant_id = getattr(conversation, "tenant_id", None)
    if not user_oid:
        raise AccessDenied("The activity has no Entra object ID.")
    if not tenant_id or tenant_id.lower() != expected_tenant_id.lower():
        raise AccessDenied("The activity is from another tenant.")
    display_name, project_roles, org_roles = lookup_roles(user_oid)
    return Caller(
        user_oid=user_oid,
        tenant_id=tenant_id,
        display_name=display_name,
        project_roles=dict(project_roles),
        org_roles=frozenset(org_roles),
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
    if action is Action.APPROVE_LESSON_SHARE:
        return not caller.is_system and Role.PMO in caller.org_roles
    if action is Action.READ_SHARED_LESSONS:
        return not caller.is_system and (Role.PMO in caller.org_roles or bool(caller.project_roles))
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
