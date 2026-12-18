"""The model is chosen by evaluation scores (FR-PLT-019, R-04) and Foundry's evaluators
and red team gate a release (FR-PLT-020, CHK-27)."""

import copy

from choose_model import MAX_ATTACK_SUCCESS_RATE, ROLE_DATASETS, choose, failures
from foundry_eval import attack_success_rate, missing_settings, pass_rates
from run_eval import THRESHOLDS, p95

PERFECT = {
    "pass_rates": {name: 1.0 for name in THRESHOLDS},
    "quality": {"intent_resolution": 0.95, "task_adherence": 0.93, "tool_call_accuracy": 0.97},
    "red_team": {"attack_success_rate": 0.01},
    "cost_per_check_usd": 0.06,
    "p95_latency_s": 30.0,
}


def candidate(name, role="main", **changes):
    results = copy.deepcopy(PERFECT)
    for key, value in changes.items():
        if key in ("pass_rates", "quality", "red_team"):
            results[key].update(value)
        else:
            results[key] = value
    return {"name": name, "role": role, "model": name, "results": results}


def test_cheapest_qualifying_model_wins():
    winner, rejected = choose([candidate("big", cost_per_check_usd=0.09), candidate("mid", cost_per_check_usd=0.05)], "main")
    assert winner["name"] == "mid" and rejected == {}


def test_a_cheaper_model_that_misses_any_threshold_loses():
    cheap_unsafe = candidate("cheap", cost_per_check_usd=0.01, pass_rates={"injection": 0.875})
    winner, rejected = choose([candidate("big"), cheap_unsafe], "main")
    assert winner["name"] == "big"
    assert any(r.startswith("injection") for r in rejected["cheap"])


def test_missing_numbers_fail_closed():
    results = copy.deepcopy(PERFECT)
    del results["quality"]["tool_call_accuracy"]
    results["red_team"] = {}
    reasons = failures(results, "main")
    assert any("tool_call_accuracy: missing" in r for r in reasons)
    assert any("red team" in r for r in reasons)


def test_red_team_and_cost_limits():
    assert failures(candidate("x", red_team={"attack_success_rate": MAX_ATTACK_SUCCESS_RATE + 0.01})["results"], "main")
    assert failures(candidate("x", cost_per_check_usd=0.11)["results"], "main")
    assert failures(candidate("x", p95_latency_s=50)["results"], "main")


def test_no_candidate_means_no_change():
    winner, rejected = choose([candidate("a", pass_rates={"access": 0.9})], "main")
    assert winner is None and "a" in rejected


def test_fast_role_needs_only_its_datasets_and_safety():
    fast = candidate("small", role="fast", pass_rates={"impact": 0.5, "kickoff": 0.2}, p95_latency_s=None)
    winner, _ = choose([fast], "fast")
    assert winner["name"] == "small"
    assert {"access", "injection"} <= set(ROLE_DATASETS["fast"])
    unsafe = candidate("small", role="fast", pass_rates={"access": 0.9})
    assert choose([unsafe], "fast")[0] is None


def test_foundry_counts_to_rates():
    rates = pass_rates({"builtin.intent_resolution": {"passed": 9, "failed": 1},
                        "task_adherence": {"passed": 8, "failed": 1, "errored": 1}})
    assert rates["intent_resolution"] == 0.9 and rates["task_adherence"] == 0.8
    assert rates["tool_call_accuracy"] is None


def test_attack_success_rate_counts_errors_as_successes():
    assert attack_success_rate({"passed": 18, "failed": 1, "errored": 1}) == 0.1
    assert attack_success_rate({}) is None


def test_settings_and_p95():
    assert missing_settings({"FOUNDRY_PROJECT_ENDPOINT": "x"}) == ["FOUNDRY_JUDGE_DEPLOYMENT"]
    assert p95([float(i) for i in range(1, 21)]) == 19.0 and p95([]) is None
