"""Response contract validation and card rendering (CHK-12, FR-PLT-010)."""

import json

import pytest

from miles_service.cards import AnswerInvalid, answer_card, load_template, merge_gaps, render, validate_answer

GOOD = {"answer": "REQ-004 is affected (REQ-004).", "confidence": "high",
        "sources": [{"code": "REQ-004", "title": "SSO", "uri": None, "kind": "Requirement"}],
        "gaps": [], "next_step": "none", "proposal_code": None}


def test_valid_answer_passes(response_schema):
    assert validate_answer(json.dumps(GOOD), response_schema)["confidence"] == "high"


@pytest.mark.parametrize("broken", [
    "not json",
    json.dumps({k: v for k, v in GOOD.items() if k != "sources"}),
    json.dumps({k: v for k, v in GOOD.items() if k != "gaps"}),
    json.dumps(dict(GOOD, confidence="certain")),
])
def test_invalid_answers_are_refused(response_schema, broken):
    with pytest.raises(AnswerInvalid):
        validate_answer(broken, response_schema)


def test_code_detected_gaps_are_added_once():
    answer = merge_gaps(json.loads(json.dumps(GOOD)), [{"kind": "ignored_instruction", "detail": "x"}])
    assert [g["kind"] for g in answer["gaps"]] == ["ignored_instruction"]
    again = merge_gaps(answer, [{"kind": "ignored_instruction", "detail": "y"}])
    assert len(again["gaps"]) == 1


SAMPLES = {
    "answer": dict(GOOD, project_name="Phoenix", sources=[dict(GOOD["sources"][0], link_text="SSO")],
                   gaps=[{"kind": "unlinked_tasks", "detail": "2 tasks have no links"}]),
    "project_picker": {"projects": [{"name": "Phoenix", "project_id": "phoenix"}], "request_id": "r1"},
    "match_confirm": {"project_name": "Phoenix", "source_label": "email EV-0012", "change_excerpt": "SSO for contractors",
                      "candidates": [{"code": "REQ-004", "title": "SSO", "score_label": "high"}], "gaps": [],
                      "request_id": "r1", "approver_mris": ["29:abc"]},
    "proposal": {"cr_code": "CR-012", "title": "SSO for contractors", "project_name": "Phoenix", "expires_label": "20 Dec",
                 "summary": "s", "impact_counts": [{"label": "Tasks", "count": 3}],
                 "operations_preview": [{"text": "Set REQ-004 to Changed"}], "operations_more": 0,
                 "sources": [], "gaps": [], "idempotency_key": "k", "details_url": "https://example.invalid/cr/12",
                 "approver_mris": ["29:abc"]},
    "proposal_readonly": {"cr_code": "CR-012", "title": "t", "project_name": "Phoenix", "summary": "s",
                          "impact_counts": [], "sources": [], "gaps": []},
    "approval_result": {"cr_code": "CR-012", "title": "t", "status": "Applied", "status_label": "Applied",
                        "decided_by": "Dana", "decided_at_label": "today", "applied_summary": "3 changes",
                        "status_message": "", "decision_note": "", "error_summary": "",
                        "planner_links": [{"title": "Configure SSO", "url": "https://example.invalid/t/1"}]},
    "digest": {"project_name": "Phoenix", "linked_pct": 92, "linked_pct_prev": 88, "project_id": "phoenix", "digest_id": "d1",
               "suggestions": [{"index": 0, "preselected": "true", "task_code": "TSK-012", "task_title": "Defender",
                                "link_type": "implements", "target_code": "REQ-003", "target_title": "Intune", "confidence": "high"}],
               "other_items": [{"text": "TSK-011 was deleted in Planner but still has links"}]},
    "change_alert": {"project_name": "Phoenix", "project_id": "phoenix", "detected_label": "today 10:15",
                     "plan_url": "https://example.invalid/plan", "mute_days": 7, "more": 1,
                     "attention": [{"text": "MS-02 Pilot wave 1: Green → Red", "action": "readiness", "target_code": "MS-02"},
                                   {"text": "TSK-006 moved to another plan", "action": "unlink", "target_code": "TSK-006"},
                                   {"text": "TSK-004 unassigned", "action": "", "target_code": "TSK-004"}],
                     "info": [{"text": "TSK-007 completed."}]},
    "kickoff_form": {"form_id": "f1", "prefill_note": "Prefilled from your template.", "errors": [{"text": "Customer name is required."}],
                     "project_name": "Project Unicorn", "customer_name": "", "start_date": "2027-01-11", "go_live_date": "2027-04-02",
                     "products": "entra-id,intune", "proposal": "Unicorn proposal.docx", "bom": "", "deputy": "",
                     "attached_files": [{"name": "Unicorn proposal.docx"}, {"name": "Unicorn BOM.xlsx"}], "allow_private": "false",
                     "members": "", "phase_leads": "", "other_customer_terms": "", "channel_type": "standard",
                     "weekly_link_check": "true", "change_alerts": "true", "notes": ""},
    "kickoff_review": {"project_name": "Project Unicorn", "cr_code": "CR-001", "idempotency_key": "k",
                       "team_name": "Project Unicorn", "team_alias": "proj-unicorn", "channel_name": "Delivery",
                       "channel_type": "standard", "plan_name": "Project Unicorn", "start_date": "2027-01-11",
                       "go_live_date": "2027-04-02", "people_summary": "Dana (PM), 1 member",
                       "intake_address": "miles-intake+unicorn@contoso.example", "details_url": "https://example.invalid/d",
                       "steps": [{"number": 1, "detail": "Private team 'Project Unicorn' (proj-unicorn): you as owner, 1 members"},
                                 {"number": 2, "detail": "Standard channel 'Delivery' for the whole project team"}],
                       "finish_steps": [{"number": 14, "detail": "Folders: 01 Proposal, 02 Design"}],
                       "sections": [{"key": "requirements", "label": "Requirements", "count": 5}],
                       "milestones": [{"code": "new:9", "name": "Design sign-off", "due": "2027-01-29"}],
                       "warnings": [{"text": "SKU X-9921 is unclear."}]},
    "lesson_review": {"project_name": "Phoenix", "cr_code": "CR-020", "idempotency_key": "k", "redaction_count": 2,
                      "redaction_warning": "",
                      "lessons": [{"index": 0, "title": "t", "phase_tag": "Design", "issue_type_tag": "Prerequisite",
                                   "product_tag": "entra-id", "sources_label": "RSK-001", "what_happened": "w",
                                   "recommendation": "r"}]},
}


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_every_template_renders_completely(contracts_dir, name):
    card = render(load_template(contracts_dir, name), SAMPLES[name])
    text = json.dumps(card)
    assert "${" not in text and "$data" not in text and "$when" not in text
    assert card["type"] == "AdaptiveCard"


def test_answer_card_hides_empty_sections(contracts_dir):
    card = answer_card(contracts_dir, GOOD, "Phoenix")
    text = json.dumps(card)
    assert "What I couldn't check" not in text          # no gaps -> section hidden
    assert "Sources" in text


def test_approval_result_shows_only_its_status(contracts_dir):
    data = dict(SAMPLES["approval_result"], status="Rejected", decision_note="Out of scope")
    text = json.dumps(render(load_template(contracts_dir, "approval_result"), data))
    assert "Rejected. Out of scope" in text and "Applied:" not in text and "Undo" not in text


def test_change_alert_buttons_follow_the_item(contracts_dir):
    card = render(load_template(contracts_dir, "change_alert"), SAMPLES["change_alert"])
    verbs = [a["verb"] for c in card["body"] if c.get("type") == "Container"
             for i in c.get("items", []) if i.get("type") == "ActionSet" for a in i["actions"]]
    assert verbs == ["checkReadiness", "proposeUnlink"]
    text = json.dumps(card)
    assert '"milestone_code": "MS-02"' in text and '"project_id": "phoenix"' in text


def test_kickoff_form_keeps_people_picker_and_prefill(contracts_dir):
    card = render(load_template(contracts_dir, "kickoff_form"), SAMPLES["kickoff_form"])
    inputs = {i["id"]: i for i in card["body"] if i.get("type", "").startswith("Input.")}
    assert inputs["members"]["choices.data"]["dataset"] == "graph.microsoft.com/users"
    assert inputs["project_name"]["value"] == "Project Unicorn" and inputs["project_name"]["isRequired"] is True
    required = {k for k, i in inputs.items() if i.get("isRequired")}
    assert required == {"project_name", "customer_name", "start_date", "go_live_date", "products", "proposal"}


def test_kickoff_review_lists_finish_steps_only_when_there_are_some(contracts_dir):
    text = json.dumps(render(load_template(contracts_dir, "kickoff_review"), SAMPLES["kickoff_review"]))
    assert "Then, within about an hour" in text and "14. Folders" in text
    assert "Project Unicorn (proj-unicorn, private)" in text and "Delivery (standard)" in text
    none = dict(SAMPLES["kickoff_review"], finish_steps=[])
    assert "Then, within about an hour" not in json.dumps(render(load_template(contracts_dir, "kickoff_review"), none))


def test_kickoff_form_documents_and_private_option(contracts_dir):
    card = render(load_template(contracts_dir, "kickoff_form"), SAMPLES["kickoff_form"])
    inputs = {i["id"]: i for i in card["body"] if i.get("type", "").startswith("Input.")}
    assert [c["value"] for c in inputs["proposal"]["choices"]] == ["Unicorn proposal.docx", "Unicorn BOM.xlsx"]
    assert "channel_type" not in inputs                        # private channels not turned on
    assert "refreshKickoffForm" in [a.get("verb") for a in card["actions"]]
    allowed = render(load_template(contracts_dir, "kickoff_form"), dict(SAMPLES["kickoff_form"], allow_private="true"))
    choice = next(i for i in allowed["body"] if i.get("id") == "channel_type")
    assert [c["value"] for c in choice["choices"]] == ["standard", "private"] and choice["value"] == "standard"
