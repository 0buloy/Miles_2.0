"""Kickoff form, template, naming, scheduling and workspace steps (CHK-23, 002)."""

from datetime import date

from miles_service.kickoff import (
    Phase, channel_name, finish_status, finish_steps, intake_address_for, parse_form, parse_template, project_slug,
    schedule_phases, undo_order, workspace_steps,
)

TODAY = date(2026, 12, 17)
GOOD = {
    "project_name": "Project Unicorn",
    "customer_name": "Tailspin Toys",
    "start_date": "2027-01-11",
    "go_live_date": "2027-04-02",
    "products": "entra-id, intune",
    "proposal": "Kickoff/Unicorn proposal.docx",
    "bom": "Kickoff/Unicorn BOM.xlsx",
    "deputy": "",
    "members": "ken@contoso.example",
    "phase_leads": "Design=ken@contoso.example",
    "other_customer_terms": "Tailspin",
    "channel_type": "",
    "weekly_link_check": "true",
    "change_alerts": "true",
    "notes": "",
}


def test_good_form_parses():
    form, errors = parse_form(GOOD, TODAY)
    assert errors == {}
    assert form.products == ("entra-id", "intune") and form.channel_type == "private"   # private by default
    assert form.customer_terms == ["Tailspin Toys", "Tailspin"]
    assert form.phase_leads == {"Design": "ken@contoso.example"}


def test_tenant_can_default_to_standard_channels():
    form, _ = parse_form(GOOD, TODAY, default_channel_type="standard")
    assert form.channel_type == "standard"
    form, _ = parse_form(dict(GOOD, channel_type="private"), TODAY, default_channel_type="standard")
    assert form.channel_type == "private"


def test_missing_and_bad_fields_are_reported_per_field():
    bad = dict(GOOD, customer_name="", go_live_date="2027-01-01", products="intune, mainframe", channel_type="secret")
    form, errors = parse_form(bad, TODAY)
    assert form is None
    assert set(errors) == {"customer_name", "go_live_date", "products", "channel_type"}
    assert "after the start date" in errors["go_live_date"]


def test_every_required_field_is_checked():
    form, errors = parse_form({}, TODAY)
    assert form is None
    assert set(errors) == {"project_name", "customer_name", "start_date", "go_live_date", "products", "proposal"}


def test_pasted_template_prefills_known_fields_only():
    text = """Kickoff template
    - Project name: Project Unicorn
    - Customer name: Tailspin Toys
    - Go-live date: 2027-04-02
    - Favourite colour: blue
    - Team members: ken@contoso.example, mia@contoso.example
    """
    assert parse_template(text) == {
        "project_name": "Project Unicorn",
        "customer_name": "Tailspin Toys",
        "go_live_date": "2027-04-02",
        "members": "ken@contoso.example, mia@contoso.example",
    }


def test_slug_and_channel_names_are_valid_and_unique():
    assert project_slug("Project Unicorn", set()) == "unicorn"
    assert project_slug("Project Unicorn", {"unicorn"}) == "unicorn-2"
    assert project_slug("Fabrikam: M365 & Teams!", set()) == "fabrikam-m365-teams"
    assert channel_name("Fabrikam: M365 & Teams?", set()) == "Fabrikam M365 Teams"
    assert channel_name("Unicorn", {"unicorn"}) == "Unicorn (2)"
    assert channel_name("_..Hidden.", set()) == "Hidden"
    assert len(channel_name("x" * 80, set())) == 50
    assert channel_name("???", set()) == ""


def test_plus_address():
    assert intake_address_for("unicorn", "Miles-Intake@contoso.example") == "miles-intake+unicorn@contoso.example"


def test_schedule_from_proposal_weeks():
    phases = [Phase("Design", 1, 3), Phase("Build", 4, 8), Phase("Pilot", 9, 10), Phase("Rollout", 11, 12)]
    dates, warnings = schedule_phases(date(2027, 1, 11), date(2027, 4, 2), phases)
    assert [(d.name, d.start.isoformat(), d.due.isoformat()) for d in dates] == [
        ("Design", "2027-01-11", "2027-01-29"),
        ("Build", "2027-02-01", "2027-03-05"),
        ("Pilot", "2027-03-08", "2027-03-19"),
        ("Rollout", "2027-03-22", "2027-04-02"),
    ]
    assert warnings == []


def test_schedule_warns_when_phases_run_past_go_live():
    _, warnings = schedule_phases(date(2027, 1, 11), date(2027, 3, 1), [Phase("Design", 1, 3), Phase("Build", 4, 12)])
    assert "after the go-live date" in warnings[0]


def test_schedule_without_weeks_splits_evenly_and_says_so():
    dates, warnings = schedule_phases(date(2027, 1, 11), date(2027, 4, 2), [Phase("Design"), Phase("Build"), Phase("Test")])
    assert dates[0].start == date(2027, 1, 11) and dates[-1].due == date(2027, 4, 2)
    assert all(d.due.weekday() < 5 for d in dates)
    assert "split evenly" in warnings[0]


def _steps(**overrides):
    form, _ = parse_form(dict(GOOD, **overrides), TODAY)
    phases, _ = schedule_phases(form.start_date, form.go_live_date, [Phase("Design", 1, 3), Phase("Build", 4, 12)])
    return workspace_steps(form, channel="Project Unicorn", existing_channel=False, existing_plan=False,
                           phases=phases, intake_address="miles-intake+unicorn@contoso.example")


def test_private_workspace_steps_and_rollback_order():
    steps = _steps()
    kinds = [s.kind for s in steps]
    # People join the team first: a private channel's members must already be team members.
    assert kinds[:6] == ["add_members", "create_channel", "add_miles_to_channel", "create_plan",
                         "add_planner_tab", "create_buckets"]
    assert "Private channel 'Project Unicorn': you as owner, 1 members" == steps[1].detail
    assert "shared only with the channel's people" in steps[3].detail
    apply_kinds = [s.kind for s in steps if s.stage == "apply"]
    assert apply_kinds[-1] == "post_welcome" and "set_baseline" in apply_kinds
    assert [s.kind for s in finish_steps(steps)] == ["grant_site_access", "create_folders", "file_documents"]
    assert "remove them from the shared Kickoff folder" in steps[-1].detail
    done = steps[: kinds.index("create_tasks")]            # the task step failed
    assert [s.kind for s in undo_order(done)] == ["create_plan", "create_channel", "add_members"]


def test_standard_channel_is_still_offered():
    steps = _steps(channel_type="standard")
    kinds = [s.kind for s in steps]
    assert kinds[:5] == ["add_members", "create_channel", "create_plan", "add_planner_tab", "create_buckets"]
    assert "add_miles_to_channel" not in kinds and "grant_site_access" not in kinds
    assert "for the delivery team" in steps[2].detail
    assert [s.kind for s in finish_steps(steps)] == ["create_folders", "file_documents"]
    assert "Kickoff folder" not in steps[-1].detail


def test_finish_steps_are_retried_not_undone():
    steps = _steps()
    assert undo_order(steps) == undo_order([s for s in steps if s.stage == "apply"])
    assert finish_status(0.5, set(), steps) == "retry"
    assert finish_status(0.5, {"grant_site_access", "create_folders", "file_documents"}, steps) == "done"
    assert finish_status(25, {"grant_site_access"}, steps) == "ask_pm"


def test_existing_channel_and_plan_are_reused():
    form, _ = parse_form(dict(GOOD, members="", phase_leads=""), TODAY)
    steps = workspace_steps(form, channel="Phoenix", existing_channel=True, existing_plan=True, phases=[],
                            intake_address="phoenix@contoso.example")
    kinds = [s.kind for s in steps]
    assert "create_channel" not in kinds and "create_plan" not in kinds and "add_members" not in kinds


def test_unicorn_fixture_form_and_expected_dates_agree():
    """The seed form and expected workspace used by EV-KO-08 stay consistent with the code."""
    import json
    from pathlib import Path

    unicorn = json.loads((Path(__file__).resolve().parents[1] / "db/seed/unicorn.json").read_text(encoding="utf-8"))
    form, errors = parse_form(unicorn["kickoff_form"], TODAY)
    assert errors == {}
    expected = unicorn["expected_workspace"]
    phases = [Phase("Design", 1, 3), Phase("Build", 4, 8), Phase("Pilot", 9, 10), Phase("Rollout", 11, 12)]
    dates, _ = schedule_phases(form.start_date, form.go_live_date, phases)
    assert {d.name: [d.start.isoformat(), d.due.isoformat()] for d in dates} == expected["phase_dates"]
    assert channel_name(form.project_name, set()) == expected["channel"]
    assert intake_address_for(project_slug(form.project_name, set()), "miles-intake@contoso.example") == expected["intake_address"]
    assert form.phase_leads == {"Build": "ken"}
    assert form.channel_type == expected["channel_type"] == "private"
