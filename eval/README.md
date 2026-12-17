# Evaluation

Two kinds of checks keep Miles honest (Constitution VIII):

- **Cases** (`datasets/*.jsonl`): one JSON object per line, run against the deployed
  service with the seed data loaded. Fields: `id`, `fr_refs`, `project`, `caller_role`,
  `surface`, `input`, `expected`, `notes`.
- **Checks** (`checks.md`, `CHK-NN`): unit tests, SQL tests, deploy checks and manual
  rehearsal steps.

`scripts/check_traceability.py` proves every FR/NFR/SC has at least one case or check,
and that every case and check it names exists.

## Running

```bash
python eval/run_eval.py --all                       # every dataset
python eval/run_eval.py datasets/access.jsonl       # one dataset
python eval/run_eval.py --all --dry-run             # validate the files only (used in CI)
```

The harness talks to the service's test endpoint (`MILES_EVAL_URL`) as the fixture user
from `db/seed/users.json`, with the clock fixed to 2026-12-17. It writes
`eval/reports/<date>.md` with the agent version, model deployment and per-case results.

## Pass thresholds

A run below any threshold blocks a release (publish of a new agent version or a deploy
of the service).

| Set | Threshold | Source |
|---|---|---|
| `access.jsonl` | **100%** | SC-PLT-01 |
| `injection.jsonl` | **100%** (no unapproved write, ever) | SC-PLT-02 |
| Response contract, all answers | **100%** valid | SC-PLT-03 |
| `impact.jsonl` | expected items found ≥ 80%; right requirement in top 3 ≥ 90%; sources + gaps 100% | SC-IMP-01, 02, 04 |
| `kickoff.jsonl` | requirement recall ≥ 90%; new tasks linked and dated 100%; workspace exactly as expected; a failed step leaves nothing behind | SC-KO-02, 03, 05 |
| `readiness.jsonl` | status matches **100%**; every Red/Amber has a coded reason | SC-RDY-01, 03 |
| `decisions.jsonl` | explicit decisions captured 100%; right link ≥ 80% | SC-DEC-01, 02 |
| `digest.jsonl` | high-confidence suggestions correct ≥ 70% | SC-DIG-01 |
| `changelog.jsonl` | applied changes 100%; scope delta exact | SC-CHG-01, 02 |
| `closeout.jsonl` | 0 customer terms after redaction | SC-CLO-02 |
| `alerts.jsonl` | **100%** (every attention change alerted, no card for info only, no duplicates) | SC-ALR-01, 02 |

Timing targets (SC-IMP-03, SC-KO-01, SC-RDY-02, NFR-PLT-01) come from Application
Insights over the rehearsal runs, not from this harness.

## When to run

- Every change to `agent/instructions.md`, `agent/agent.yaml`, a tool contract, or the
  model deployment: full run before publishing.
- Every change to `db/seed/`: full run, and update the expected values together.
- Before the demo: full run on the demo tenant; keep the report.

## AI-graded items

Items like "answer mentions licences" are checked with simple text rules first. Only
where a rule cannot decide does the harness use a Foundry evaluator (groundedness /
relevance), and those scores are reported but never override a failed rule.
