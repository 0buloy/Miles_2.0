"""propose_changes validates every operation before anything is stored (FR-PLT-007, FR-KO-004)."""

from miles_service.tools.propose_changes import validate_operations


def op(name, ref, record_type=None, fields=None, link=None, planner=None):
    return {"op": name, "ref": ref, "record_type": record_type, "fields": fields, "link": link,
            "planner": planner, "reason": "r", "source_evidence_codes": []}


def f(**kw):
    return [{"name": k, "value": v} for k, v in kw.items()]


def test_valid_kickoff_with_linked_task():
    ops = [
        op("create_record", "new:1", "Requirement", f(title="Single sign-on for all staff")),
        op("create_planner_task", "new:2", planner={"title": "Configure SSO", "bucket": "Build", "why_note": "Why: new:1"}),
        op("add_link", "new:2", link={"from_ref": "new:2", "to_ref": "new:1", "link_type": "implements"}),
    ]
    assert validate_operations("Kickoff", ops, None) == []


def test_new_task_without_reason_is_rejected():
    ops = [op("create_planner_task", "new:1", planner={"title": "x", "bucket": None, "why_note": "Why"})]
    assert any("needs an implements" in e for e in validate_operations("Kickoff", ops, None))


def test_link_rules_are_enforced():
    ops = [op("add_link", "REQ-004", link={"from_ref": "REQ-004", "to_ref": "TSK-001", "link_type": "implements"})]
    assert any("does not allow Requirement->Task" in e for e in validate_operations("ChangeImpact", ops, None))


def test_planner_fields_and_unknown_statuses_are_rejected():
    ops = [
        op("update_record", "REQ-004", fields=f(due_date="2027-01-01")),
        op("set_status", "RSK-001", fields=f(status="Done")),
    ]
    errors = validate_operations("ChangeImpact", ops, None)
    assert any("cannot be updated" in e for e in errors) and any("not a status of Risk" in e for e in errors)


def test_undefined_temp_ref_and_wrong_kind_ops():
    ops = [op("add_link", "TSK-001", link={"from_ref": "TSK-001", "to_ref": "new:9", "link_type": "implements"})]
    assert any("not created in this proposal" in e for e in validate_operations("ChangeImpact", ops, None))
    ops = [op("set_status", "REQ-004", fields=f(status="Removed"))]
    assert any("not allowed in a LinkSuggestion" in e for e in validate_operations("LinkSuggestion", ops, None))


def test_revert_needs_target():
    assert validate_operations("Revert", [op("set_status", "REQ-004", fields=f(status="Active"))], None)
