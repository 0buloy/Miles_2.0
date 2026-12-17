"""Records and links (data-model.md).

LINK_RULES is the single source of truth for which (from -> to) pairs a link
type allows. The SQL CHECK constraint only lists type names.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

RECORD_TYPES = ("Requirement", "Prerequisite", "Decision", "Risk", "Milestone", "Task", "Lesson", "Evidence")

CODE_PREFIX: Mapping[str, str] = {
    "Requirement": "REQ", "Prerequisite": "PRE", "Decision": "DEC", "Risk": "RSK",
    "Milestone": "MS", "Task": "TSK", "Lesson": "LES", "Evidence": "EV",
}
TYPE_BY_PREFIX = {v: k for k, v in CODE_PREFIX.items()}

LINK_RULES: Mapping[str, frozenset[tuple[str, str]]] = {
    "implements": frozenset({("Task", "Requirement")}),
    "requires": frozenset({("Requirement", "Prerequisite")}),
    "satisfies": frozenset({("Task", "Prerequisite")}),
    "gates": frozenset({("Prerequisite", "Milestone")}),
    "part_of": frozenset({("Task", "Milestone")}),
    "constrains": frozenset({("Decision", "Requirement"), ("Decision", "Task"), ("Decision", "Prerequisite")}),
    "threatens": frozenset({("Risk", "Requirement"), ("Risk", "Milestone"), ("Risk", "Task")}),
    "mitigates": frozenset({("Task", "Risk")}),
    "supersedes": frozenset({("Decision", "Decision"), ("Requirement", "Requirement")}),
    "learned_from": frozenset({("Prerequisite", "Lesson"), ("Risk", "Lesson")}),
    "evidenced_by": frozenset({(t, "Evidence") for t in RECORD_TYPES if t != "Evidence"}),
}

# Links that give a task its "why" (link_health.sql, digest).
TASK_REASON_LINKS = frozenset({"implements", "satisfies", "mitigates", "part_of"})

# Fields a proposal may update, per type. Planner fields are never here (Constitution I).
UPDATABLE_FIELDS: Mapping[str, frozenset[str]] = {
    "Requirement": frozenset({"title", "description"}),
    "Prerequisite": frozenset({"title", "description", "done_criteria", "owner_side", "waived"}),
    "Decision": frozenset({"title", "statement", "rationale", "decided_by_text", "decided_at"}),
    "Risk": frozenset({"title", "description", "likelihood", "impact", "mitigation"}),
    "Milestone": frozenset({"name"}),
    "Lesson": frozenset({"title", "context", "what_happened", "recommendation", "product_tag", "phase_tag", "issue_type_tag"}),
}

STATUSES: Mapping[str, frozenset[str]] = {
    "Requirement": frozenset({"Active", "Changed", "Removed", "Superseded"}),
    "Decision": frozenset({"Active", "Superseded", "Reversed"}),
    "Risk": frozenset({"Open", "Closed", "Occurred"}),
}

_CODE = re.compile(r"^(REQ|PRE|DEC|RSK|MS|TSK|LES|EV|CR)-(\d{2,5})$")
_TEMP = re.compile(r"^new:\d{1,4}$")


class LinkRuleError(ValueError):
    code = "validation_error"


def type_of_code(code: str) -> str:
    match = _CODE.match(code)
    if not match or match.group(1) == "CR":
        raise LinkRuleError(f"{code!r} is not a record code")
    return TYPE_BY_PREFIX[match.group(1)]


def is_temp_ref(ref: str) -> bool:
    return bool(_TEMP.match(ref))


def validate_link(link_type: str, from_type: str, to_type: str) -> None:
    allowed = LINK_RULES.get(link_type)
    if allowed is None:
        raise LinkRuleError(f"Unknown link type {link_type!r}")
    if (from_type, to_type) not in allowed:
        pairs = ", ".join(f"{a}->{b}" for a, b in sorted(allowed))
        raise LinkRuleError(f"{link_type} does not allow {from_type}->{to_type} (allowed: {pairs})")


def format_code(record_type: str, number: int) -> str:
    width = 4 if record_type in ("Lesson", "Evidence") else (2 if record_type == "Milestone" else 3)
    return f"{CODE_PREFIX[record_type]}-{number:0{width}d}"
