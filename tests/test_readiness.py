"""Readiness rules, boundary by boundary (CHK-15, FR-RDY-003)."""

from datetime import date

from miles_service.config import ReadinessSettings
from miles_service.readiness import GatingPrerequisite, OpenRisk, TaskLive, evaluate, working_days_between

TODAY = date(2026, 12, 17)          # a Thursday
S = ReadinessSettings()


def task(code, pct, due=None, deleted=False):
    return TaskLive(code=code, title=code, percent_complete=pct, due=due, deleted_in_planner=deleted)


def run(prereqs=(), tasks=(), risks=(), due=date(2027, 3, 1), planner=True):
    return evaluate(today=TODAY, milestone_due=due, prerequisites=list(prereqs), part_of_tasks=list(tasks),
                    open_risks=list(risks), settings=S, planner_available=planner)


def test_all_done_is_green():
    pre = GatingPrerequisite("PRE-001", "IdP access", False, (task("TSK-001", 100),))
    assert run([pre], [task("TSK-002", 100)]).rag == "Green"


def test_prerequisite_without_task_is_red_and_a_gap():
    result = run([GatingPrerequisite("PRE-004", "Pilot group", False, ())])
    assert result.rag == "Red"
    assert result.reasons[0].rule == "prerequisite_without_task"
    assert result.gaps[0]["kind"] == "prerequisite_without_task"


def test_only_deleted_tasks_counts_as_no_task():
    result = run([GatingPrerequisite("PRE-002", "DNS", False, (task("TSK-011", 50, deleted=True),))])
    assert result.rag == "Red"


def test_waived_prerequisite_does_not_count():
    assert run([GatingPrerequisite("PRE-004", "x", True, ())]).rag == "Green"


def test_overdue_task_is_red():
    assert run(tasks=[task("TSK-010", 40, due=date(2026, 12, 16))]).rag == "Red"
    assert run(tasks=[task("TSK-010", 40, due=TODAY)]).rag == "Green"          # due today is not overdue


def test_risk_score_boundaries():
    assert run(risks=[OpenRisk("RSK-001", "r", 15)]).rag == "Red"
    assert run(risks=[OpenRisk("RSK-001", "r", 14)]).rag == "Amber"
    assert run(risks=[OpenRisk("RSK-001", "r", 8)]).rag == "Amber"
    assert run(risks=[OpenRisk("RSK-001", "r", 7)]).rag == "Green"


def test_soon_window_makes_open_work_amber():
    pre = GatingPrerequisite("PRE-001", "x", False, (task("TSK-001", 50, due=date(2026, 12, 30)),))
    soon = date(2026, 12, 31)       # 10 working days after 17 Dec 2026
    later = date(2027, 1, 4)        # 11 working days
    assert working_days_between(TODAY, soon) == 10
    assert run([pre], due=soon).rag == "Amber"
    assert run([pre], due=later).rag == "Green"
    assert run(tasks=[task("TSK-003", 0, due=date(2026, 12, 30))], due=soon).rag == "Amber"


def test_passed_milestone_with_open_work_is_red():
    assert run(tasks=[task("TSK-003", 50)], due=date(2026, 12, 10)).rag == "Red"


def test_no_date_skips_date_rules_and_says_so():
    result = run(tasks=[task("TSK-003", 0)], due=None)
    assert result.rag == "Green"
    assert any("no date" in g["detail"] for g in result.gaps)


def test_planner_unavailable_gives_no_status():
    result = run(planner=False)
    assert result.rag is None and result.gaps[0]["kind"] == "planner_unavailable"


def test_task_due_after_milestone_is_red():
    milestone = date(2027, 1, 12)
    late = run(tasks=[task("TSK-002", 50, due=date(2027, 1, 15))], due=milestone)
    assert late.rag == "Red" and late.reasons[0].rule == "task_due_after_milestone"
    on_time = run(tasks=[task("TSK-002", 50, due=date(2027, 1, 12))], due=milestone)
    assert on_time.rag == "Green"
    done_late = run(tasks=[task("TSK-002", 100, due=date(2027, 1, 15))], due=milestone)
    assert done_late.rag == "Green"


def test_prerequisite_task_due_after_milestone_is_red():
    pre = GatingPrerequisite("PRE-003", "Licences", False, (task("TSK-016", 0, due=date(2027, 3, 2)),))
    assert run([pre], due=date(2027, 3, 1)).rag == "Red"
