"""Executor for `propose_changes`: the ONLY tool that writes, and only a proposal.

Contract: specs/000-platform/contracts/tools/propose_changes.json.
FR-PLT-007, FR-KO-004. Applying is approvals.apply(), which the model cannot reach.
"""

from __future__ import annotations

from typing import Any

from ..records import (
    STATUSES,
    TASK_REASON_LINKS,
    UPDATABLE_FIELDS,
    LinkRuleError,
    is_temp_ref,
    type_of_code,
    validate_link,
)
from . import ToolContext, ToolError

CREATABLE_TYPES = frozenset({"Requirement", "Prerequisite", "Decision", "Risk", "Milestone", "Lesson"})
OPS_BY_KIND = {
    "LinkSuggestion": frozenset({"add_link"}),
    "LessonDraft": frozenset({"create_record", "update_record", "add_link"}),
}


def _fields(op: dict[str, Any]) -> dict[str, Any]:
    return {f["name"]: f["value"] for f in (op.get("fields") or [])}


def validate_operations(kind: str, operations: list[dict[str, Any]], reverts_code: str | None) -> list[str]:
    """Return a list of problems; empty means the proposal may be stored. Pure: no I/O."""
    errors: list[str] = []
    ref_types: dict[str, str] = {}

    if kind == "Revert" and not reverts_code:
        errors.append("A Revert proposal needs reverts_code.")
    allowed_ops = OPS_BY_KIND.get(kind)

    # Pass 1: temporary refs created by this proposal.
    for i, op in enumerate(operations):
        ref = op["ref"]
        if op["op"] in ("create_record", "create_planner_task"):
            if not is_temp_ref(ref):
                errors.append(f"op {i}: {op['op']} needs a temporary ref like new:1, got {ref!r}")
            elif ref in ref_types:
                errors.append(f"op {i}: temporary ref {ref} is defined twice")
            elif op["op"] == "create_planner_task":
                ref_types[ref] = "Task"
            elif op.get("record_type") in CREATABLE_TYPES:
                ref_types[ref] = op["record_type"]
            else:
                errors.append(f"op {i}: create_record needs record_type in {sorted(CREATABLE_TYPES)}")

    def resolve(ref: str, where: str) -> str | None:
        if is_temp_ref(ref):
            if ref not in ref_types:
                errors.append(f"{where}: {ref} is not created in this proposal")
            return ref_types.get(ref)
        try:
            return type_of_code(ref)
        except LinkRuleError as exc:
            errors.append(f"{where}: {exc}")
            return None

    # Pass 2: each operation.
    reason_links: set[str] = set()
    for i, op in enumerate(operations):
        where, name = f"op {i} ({op['op']})", op["op"]
        if allowed_ops is not None and name not in allowed_ops:
            errors.append(f"{where}: not allowed in a {kind} proposal")
            continue
        fields = _fields(op)
        if name == "create_record":
            if not fields:
                errors.append(f"{where}: fields are required")
        elif name == "update_record":
            rtype = resolve(op["ref"], where)
            bad = set(fields) - UPDATABLE_FIELDS.get(rtype or "", frozenset())
            if not fields or bad:
                errors.append(f"{where}: fields {sorted(bad) or '(none)'} cannot be updated on {rtype}")
        elif name == "set_status":
            rtype = resolve(op["ref"], where)
            status = fields.get("status")
            if status not in STATUSES.get(rtype or "", frozenset()):
                errors.append(f"{where}: {status!r} is not a status of {rtype}")
        elif name in ("add_link", "remove_link"):
            link = op.get("link")
            if not link:
                errors.append(f"{where}: link is required")
                continue
            from_type, to_type = resolve(link["from_ref"], where), resolve(link["to_ref"], where)
            if from_type and to_type:
                try:
                    validate_link(link["link_type"], from_type, to_type)
                except LinkRuleError as exc:
                    errors.append(f"{where}: {exc}")
            if name == "add_link" and link["link_type"] in TASK_REASON_LINKS:
                reason_links.add(link["from_ref"])
        elif name == "create_planner_task":
            planner = op.get("planner")
            if not planner or not planner.get("why_note", "").strip():
                errors.append(f"{where}: a Planner task needs a title and a Why note")
        elif name == "update_planner_task_note":
            if resolve(op["ref"], where) != "Task":
                errors.append(f"{where}: ref must be a task code (TSK-…)")
            if not (op.get("planner") or {}).get("why_note"):
                errors.append(f"{where}: why_note is required")

    # Every new task needs a reason (FR-KO-004, Constitution: links are created with the work).
    for ref, rtype in ref_types.items():
        if rtype == "Task" and ref not in reason_links:
            errors.append(f"{ref}: a new task needs an implements, satisfies, mitigates or part_of link")
    return errors


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    problems = validate_operations(args["kind"], args["operations"], args.get("reverts_code"))
    if problems:
        raise ToolError("validation_error", "; ".join(problems[:10]))
    # T013: allocate the CR code, record base_versions (row_ver of every existing ref),
    # set expires_at = now + settings.proposal_ttl_hours, insert change_request with
    # status Proposed, then ask the Teams layer to send the proposal card.
    raise NotImplementedError("T013 (FR-PLT-007): persist the proposal")
