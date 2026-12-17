"""Approve, reject, expire, apply and revert proposals (FR-PLT-008, FR-PLT-009).

`approvals.apply()` is the ONLY code path that writes to Planner, SharePoint or
the project tables (Constitution II, CHK-03). It is reached from card verbs,
never from the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .identity import AccessDenied, Caller, approval_action_for, authorize


class Outcome(StrEnum):
    OK = "ok"
    ALREADY_APPLIED = "already_applied"   # idempotent repeat of the same tap
    NOT_PROPOSED = "not_proposed"
    WRONG_ROLE = "wrong_role"
    EXPIRED = "expired"
    STALE = "stale"
    BAD_KEY = "bad_key"


@dataclass(frozen=True)
class Proposal:
    cr_code: str
    project_id: str
    kind: str
    status: str
    expires_at: datetime
    base_versions: dict[str, int]          # {"Requirement:4": 12345}
    idempotency_key: str
    decided_by: str | None = None


def check_can_apply(
    caller: Caller,
    proposal: Proposal,
    *,
    now: datetime,
    current_versions: dict[str, int],
    idempotency_key: str,
) -> Outcome:
    """Every check that runs before an apply (CHK-04). Pure: no I/O."""
    if idempotency_key != proposal.idempotency_key:
        return Outcome.BAD_KEY
    if proposal.status in ("Applied", "Approved"):
        return Outcome.ALREADY_APPLIED
    if proposal.status != "Proposed":
        return Outcome.NOT_PROPOSED
    try:
        authorize(caller, proposal.project_id, approval_action_for(proposal.kind))
    except AccessDenied:
        return Outcome.WRONG_ROLE
    if now >= proposal.expires_at:
        return Outcome.EXPIRED
    for key, version in proposal.base_versions.items():
        if current_versions.get(key) != version:
            return Outcome.STALE
    return Outcome.OK


USER_MESSAGES = {
    Outcome.ALREADY_APPLIED: "This change was already applied.",
    Outcome.NOT_PROPOSED: "This proposal is no longer open.",
    Outcome.WRONG_ROLE: "Only the project's PM or deputy can approve this.",
    Outcome.EXPIRED: "This proposal expired. Ask me to run the check again.",
    Outcome.STALE: "Records changed after this was drafted. Ask me to run the check again.",
    Outcome.BAD_KEY: "This card is out of date. Please use the latest card.",
}


async def apply(caller: Caller, cr_code: str, idempotency_key: str, decision_note: str | None = None) -> Outcome:
    """Approve and apply a proposal. Task T014 (000-platform).

    Steps, in order:
      1. Lock the change_request row (UPDLOCK, HOLDLOCK) and load it as a Proposal.
      2. Read current row versions of every record in base_versions.
      3. check_can_apply(); on EXPIRED or STALE set that status; on any non-OK return.
      4. Set status Approved (decided_by_oid, decided_at, decision_note).
      5. In one SQL transaction apply the operations in order: records, statuses, links,
         recording "before" for each. Planner operations run last; every created task ID
         is recorded so a failure can delete them (compensation), then the SQL transaction
         rolls back and the status becomes Failed with the error.
      6. Write before_after, set Applied and applied_at, push changed records to the
         miles-records index, and update the card in place (approval_result).
      7. For LessonDraft: redact the lessons again, set the ones the PM ticked to Approved
         (approved_by_oid, approved_at) and push them to miles-lessons; set the unticked
         ones to Rejected (007, FR-CLO-005).
      8. For Kickoff: run the apply-stage steps of workspace_plan in order (kickoff.py);
         on failure undo with kickoff.undo_order(), which for a new project is one call,
         delete the team (FR-KO-015); on success insert a kickoff_finish row with the
         finish-stage steps (FR-KO-018).
    """
    raise NotImplementedError("T014: approvals.apply")


async def finish(project_id: str, now: datetime) -> str:
    """Run the remaining finish-stage steps of an Applied Kickoff (002, FR-KO-018), called by
    the planner-sync job for each Open kickoff_finish row. Writes only what the approved
    workspace plan lists. Uses kickoff.finish_status(): 'retry' leaves the row Open,
    'done' tells the PM the files are ready, 'ask_pm' sets HandedToPM and tells the PM
    what is left and that the admin can grant the site by hand. Task T216."""
    raise NotImplementedError("T216: approvals.finish")


async def reject(caller: Caller, cr_code: str, note: str | None) -> Outcome:
    """Set Rejected with the note, after the same role check as apply. Task T014."""
    raise NotImplementedError("T014: approvals.reject")


async def expire_due(now: datetime) -> int:
    """Mark Proposed rows past expires_at as Expired and update their cards. Task T014."""
    raise NotImplementedError("T014: approvals.expire_due")


def revert_operations(before_after: list[dict]) -> list[dict]:
    """Build the operations of a Revert proposal from an applied change's before_after.

    Each recorded entry is {"op": ..., "ref": ..., "before": {...}, "after": {...}}.
    Reverts run in reverse order: added links are removed, removed links re-added,
    created records set to Removed/Closed status, updated fields restored, created
    Planner tasks get a "Reverted by CR-xxx" note (they are not deleted). Task T014.
    """
    raise NotImplementedError("T014: approvals.revert_operations")
