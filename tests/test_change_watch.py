"""Planner change detection and alert rules (CHK-21, 008-planner-alerts)."""

from datetime import date, datetime

from miles_service.change_watch import (
    Alert, ChangeEvent, TaskContext, WatchState, as_before, build_batch, describe, detect, in_send_window,
    milestone_alert, task_alerts,
)
from miles_service.config import ReadinessSettings
from miles_service.readiness import TaskLive, evaluate

PLAN = "plan-phoenix"
TODAY = date(2026, 12, 17)


def state(etag="e1", plan=PLAN, bucket="Build", due=date(2027, 1, 8), pct=50, people=1):
    return WatchState(etag=etag, plan_id=plan, bucket_name=bucket, due=due, percent_complete=pct, assignee_count=people)


def kinds(events):
    return [e.kind for e in events]


def test_first_sighting_is_a_baseline():
    assert detect("TSK-002", None, state(), PLAN) == []


def test_same_etag_means_no_change_even_if_fields_differ():
    assert detect("TSK-002", state(), state(due=date(2027, 2, 1)), PLAN) == []


def test_due_date_moved():
    events = detect("TSK-002", state(), state(etag="e2", due=date(2027, 1, 15)), PLAN)
    assert events == [ChangeEvent("TSK-002", "DueMoved", "2027-01-08", "2027-01-15")]
    assert describe(events[0]) == "due date moved from 2027-01-08 to 2027-01-15."


def test_completed_reopened_bucket_and_unassigned():
    assert kinds(detect("T", state(), state(etag="e2", pct=100), PLAN)) == ["Completed"]
    assert kinds(detect("T", state(pct=100), state(etag="e2", pct=60), PLAN)) == ["Reopened"]
    assert kinds(detect("T", state(), state(etag="e2", bucket="Blocked"), PLAN)) == ["BucketMoved"]
    assert kinds(detect("T", state(), state(etag="e2", people=0), PLAN)) == ["Unassigned"]
    assert kinds(detect("T", state(), state(etag="e2", pct=70), PLAN)) == []      # progress alone is not an event


def test_moved_to_another_plan_is_not_deleted():
    assert kinds(detect("T", state(), state(etag="e2", plan="plan-other"), PLAN)) == ["PlanMoved"]
    assert kinds(detect("T", state(), None, PLAN)) == ["Deleted"]


def test_event_key_is_stable():
    a = ChangeEvent("T", "DueMoved", "2027-01-08", "2027-01-15")
    assert a.key == ChangeEvent("T", "DueMoved", "2027-01-08", "2027-01-15").key


def readiness(tasks, milestone_due=date(2027, 1, 12)):
    return evaluate(today=TODAY, milestone_due=milestone_due, prerequisites=[], part_of_tasks=tasks,
                    open_risks=[], settings=ReadinessSettings())


def test_due_date_moved_past_milestone_turns_it_red():
    now = TaskLive("TSK-002", "Migrate wave 1", 50, date(2027, 1, 15))
    before = as_before(now, state(due=date(2027, 1, 8)))
    alert = milestone_alert("MS-02", "Pilot wave 1", readiness([before]), readiness([now]))
    assert alert is not None and alert.level == "attention" and alert.rule == "milestone_worse"
    assert "Green → Red" in alert.text and "TSK-002" in alert.codes


def test_recovery_to_green_is_announced_and_no_change_is_silent():
    late = TaskLive("TSK-002", "t", 50, date(2027, 1, 15))
    fixed = TaskLive("TSK-002", "t", 50, date(2027, 1, 9))
    assert milestone_alert("MS-02", "Pilot", readiness([late]), readiness([fixed])).rule == "milestone_recovered"
    assert milestone_alert("MS-02", "Pilot", readiness([fixed]), readiness([fixed])) is None


def test_task_alert_levels():
    tasks = {"TSK-004": TaskContext("SSO", gating=True), "TSK-014": TaskContext("Lunch", gating=False)}
    events = [
        ChangeEvent("TSK-004", "Unassigned"),
        ChangeEvent("TSK-014", "Unassigned"),
        ChangeEvent("TSK-004", "BucketMoved", "Build", "Blocked"),
        ChangeEvent("TSK-004", "BucketMoved", "Build", "Test"),
        ChangeEvent("TSK-011", "Deleted"),
        ChangeEvent("TSK-004", "Completed"),
    ]
    levels = [(a.rule, a.level) for a in task_alerts(events, tasks, frozenset({"Blocked"}))]
    assert levels == [
        ("task_unassigned", "attention"),
        ("task_unassigned", "info"),
        ("task_in_alert_bucket", "attention"),
        ("task_bucketmoved", "info"),
        ("task_deleted", "attention"),
        ("task_completed", "info"),
    ]


def test_batch_needs_attention_and_never_repeats():
    info = Alert("info", "task_completed", "TSK-004 completed.", ("TSK-004",), ("k1",))
    attention = Alert("attention", "task_deleted", "TSK-011 deleted.", ("TSK-011",), ("k2",))
    assert build_batch([info], set()).send is False
    batch = build_batch([info, attention], set())
    assert batch.send and batch.attention == [attention] and batch.info == [info]
    assert build_batch([info, attention], {"k1", "k2"}).send is False


def test_batch_is_capped():
    alerts = [Alert("attention", "r", f"a{i}", (), (f"k{i}",)) for i in range(12)]
    batch = build_batch(alerts, set(), max_items=10)
    assert len(batch.attention) == 10 and batch.more == 2


def test_send_window_and_mute():
    thursday_10 = datetime(2026, 12, 17, 10, 0)
    assert in_send_window(thursday_10)
    assert not in_send_window(datetime(2026, 12, 17, 19, 0))
    assert not in_send_window(datetime(2026, 12, 19, 10, 0))          # Saturday
    assert not in_send_window(thursday_10, muted_until=datetime(2026, 12, 20))
