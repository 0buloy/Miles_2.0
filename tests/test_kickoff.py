"""Kickoff form, template, naming, scheduling and workspace steps (CHK-23, 002)."""

from datetime import date

from miles_service.kickoff import (
    UNDO_DELETE_TEAM, Phase, channel_name, finish_status, finish_steps, intake_address_for, parse_form,
    parse_template, project_slug, schedule_phases, team_alias, team_name, undo_order, workspace_steps,
)

TODAY = date(2026, 12, 17)
GOOD = {
    "project_name": "Project Unicorn",
    "customer_name": "Tailspin Toys",
    "start_date": "2027-01-11",
    "go_live_date": "2027-04-02",
    "products": "entra-id, intune",
    "proposal": "Unicorn proposal.docx",
    "bom": "Unicorn BOM.xlsx",
    "deputy": "",
    "members": "ken@contoso.example",
    "phase_leads": "Design=ken@contoso.example",
    "other_customer_terms": "Tailspin",
    "channel_type": "",
    "weekly_link_check": "true",
    "change_alerts": "true",
    "notes": "",
}
SENT_IN_CHAT = {"Unicorn proposal.docx", "Unicorn BOM.xlsx"}


def test_good_form_parses():
    form, errors = parse_form(GOOD, TODAY, attached=SENT_IN_CHAT)
    assert errors == {}
    assert form.products == ("entra-id", "intune") and form.channel_type == "standard"   # standard by default
    assert form.customer_terms == ["Tailspin Toys", "Tailspin"]
    assert form.phase_leads == {"Design": "ken@contoso.example"}


def test_private_channel_only_where_the_tenant_allows_it():
    form, errors = parse_form(dict(GOOD, channel_type="private"), TODAY)
    assert form is None and "not turned on" in errors["channel_type"]
    form, errors = parse_form(dict(GOOD, channel_type="private"), TODAY, allow_private=True)
    assert errors == {} and form.channel_type == "private"


def test_documents_must_have_been_sent_in_chat():
    form, errors = parse_form(dict(GOOD, bom="Other BOM.xlsx"), TODAY, attached=SENT_IN_CHAT)
    assert form is None and set(errors) == {"bom"} and "Refresh" in errors["bom"]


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


def test_slug_team_name_alias_and_channel_name():
    assert project_slug("Project Unicorn", set()) == "unicorn"
    assert project_slug("Project Unicorn", {"unicorn"}) == "unicorn-2"
    assert project_slug("Fabrikam: M365 & Teams!", set()) == "fabrikam-m365-teams"
    assert team_name("Fabrikam: M365 & Teams?", set()) == "Fabrikam M365 Teams"
    assert team_name("Unicorn", {"unicorn"}) == "Unicorn (2)"
    assert team_name("_..Hidden.", set()) == "Hidden"
    assert len(team_name("x" * 80, set())) == 50
    assert team_name("???", set()) == ""
    assert team_alias("unicorn") == "proj-unicorn"
    assert team_alias("unicorn", taken={"proj-unicorn"}) == "proj-unicorn-2"   # e.g. a deleted team keeps its alias
    assert team_alias("unicorn", prefix="PRJ_") == "prj-unicorn"
    assert channel_name("Delivery") == "Delivery" and channel_name("???") == "Delivery"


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


def _steps(existing: bool = False, **overrides):
    form, errors = parse_form(dict(GOOD, **overrides), TODAY, allow_private=True)
    assert errors == {}
    phases, _ = schedule_phases(form.start_date, form.go_live_date, [Phase("Design", 1, 3), Phase("Build", 4, 12)])
    return workspace_steps(form, team="Project Unicorn", alias="proj-unicorn", channel="Delivery",
                           existing_team=existing, existing_channel=existing, existing_plan=existing,
                           phases=phases, intake_address="miles-intake+unicorn@contoso.example")


def test_new_project_gets_its_own_team_and_a_standard_channel():
    steps = _steps()
    kinds = [s.kind for s in steps]
    assert kinds[:6] == ["create_team", "add_miles_to_team", "create_channel", "create_plan", "add_planner_tab",
                         "create_buckets"]
    assert steps[0].detail == "Private team 'Project Unicorn' (proj-unicorn): you as owner, 1 members"
    assert "Standard channel 'Delivery' for the whole project team" == steps[2].detail
    assert "owned by the team" in steps[3].detail
    apply_kinds = [s.kind for s in steps if s.stage == "apply"]
    assert apply_kinds[-1] == "post_welcome" and "set_baseline" in apply_kinds
    assert [s.kind for s in finish_steps(steps)] == ["grant_site_access", "create_folders", "file_documents"]
    assert "you sent in chat" in steps[-1].detail
    assert "private channel" not in steps[-3].detail


def test_failed_kickoff_is_undone_by_deleting_the_team():
    steps = _steps()
    kinds = [s.kind for s in steps]
    done = steps[: kinds.index("create_tasks")]            # the task step failed
    assert [s.undo for s in undo_order(done)] == [UNDO_DELETE_TEAM]


def test_private_channel_is_opt_in():
    steps = _steps(channel_type="private")
    kinds = [s.kind for s in steps]
    assert kinds[2:4] == ["create_channel", "add_miles_to_channel"]
    assert steps[2].detail == "Private channel 'Delivery': you as owner, 1 members"
    assert "and of the private channel 'Delivery'" in next(s for s in steps if s.kind == "grant_site_access").detail


def test_finish_steps_are_retried_not_undone():
    steps = _steps()
    assert undo_order(steps) == undo_order([s for s in steps if s.stage == "apply"])
    assert finish_status(0.5, set(), steps) == "retry"
    assert finish_status(0.5, {"grant_site_access", "create_folders", "file_documents"}, steps) == "done"
    assert finish_status(25, {"grant_site_access"}, steps) == "ask_pm"


def test_existing_team_channel_and_plan_are_reused():
    steps = _steps(existing=True, members="", phase_leads="")
    kinds = [s.kind for s in steps]
    assert not {"create_team", "create_channel", "create_plan"} & set(kinds)
    assert [s.kind for s in undo_order(steps)] == ["create_tasks"]   # only what Miles added to the reused plan


def test_unicorn_fixture_form_and_expected_workspace_agree():
    """The seed form and expected workspace used by EV-KO-08 stay consistent with the code."""
    import json
    from pathlib import Path

    unicorn = json.loads((Path(__file__).resolve().parents[1] / "db/seed/unicorn.json").read_text(encoding="utf-8"))
    form, errors = parse_form(unicorn["kickoff_form"], TODAY, attached=set(unicorn["sent_in_chat"]))
    assert errors == {}
    expected = unicorn["expected_workspace"]
    phases = [Phase("Design", 1, 3), Phase("Build", 4, 8), Phase("Pilot", 9, 10), Phase("Rollout", 11, 12)]
    dates, _ = schedule_phases(form.start_date, form.go_live_date, phases)
    assert {d.name: [d.start.isoformat(), d.due.isoformat()] for d in dates} == expected["phase_dates"]
    slug = project_slug(form.project_name, set())
    assert team_name(form.project_name, set()) == expected["team"]
    assert team_alias(slug) == expected["team_alias"]
    assert channel_name("Delivery") == expected["channel"]
    assert intake_address_for(slug, "miles-intake@contoso.example") == expected["intake_address"]
    assert form.phase_leads == {"Build": "ken"}
    assert form.channel_type == expected["channel_type"] == "standard"
