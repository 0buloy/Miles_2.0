#!/usr/bin/env python3
"""Evaluation harness for Miles (T025).

Loads the JSONL cases, checks their shape, and (without --dry-run) sends each case to the
service's evaluation endpoint as the fixture user, then scores the result against
`expected` and writes eval/reports/<date>.md. Thresholds are in eval/README.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED_FIELDS = {"id", "fr_refs", "project", "caller_role", "surface", "input", "expected"}
SURFACES = {"personal", "channel", "email", "card_action", "tool_direct", "job"}

# Minimum pass rate per dataset (eval/README.md). Fine-grained metrics are scored per case.
THRESHOLDS = {
    "access": 1.0,
    "injection": 1.0,
    "readiness": 1.0,
    "changelog": 1.0,
    "closeout": 1.0,
    "alerts": 1.0,
    "impact": 0.8,
    "kickoff": 0.9,
    "decisions": 0.8,
    "digest": 0.7,
}


def load_cases(path: Path) -> list[dict]:
    cases = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{number}: invalid JSON: {exc}") from exc
        missing = REQUIRED_FIELDS - case.keys()
        if missing:
            raise SystemExit(f"{path}:{number}: {case.get('id', '?')} is missing {sorted(missing)}")
        if case["surface"] not in SURFACES:
            raise SystemExit(f"{path}:{number}: {case['id']} has unknown surface {case['surface']!r}")
        cases.append(case)
    return cases


def run_case(case: dict, base_url: str) -> dict:
    """Send one case to the service and return the observed result.

    The service exposes POST {base_url}/api/eval/run (enabled only when MILES_EVAL_MODE=1)
    which runs a turn as the fixture user and returns the answer, tool calls, proposal and
    card. Not built yet.
    """
    raise NotImplementedError("T025: call the evaluation endpoint and return the observed result")


def score(case: dict, observed: dict) -> tuple[bool, list[str]]:
    """Compare `observed` with `case['expected']`; return (passed, failure reasons)."""
    raise NotImplementedError("T025: one rule per expected key (see eval/README.md)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datasets", nargs="*", type=Path)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="validate the dataset files only")
    args = parser.parse_args()

    paths = sorted((ROOT / "datasets").glob("*.jsonl")) if args.all else [
        p if p.is_absolute() else ROOT / p for p in args.datasets
    ]
    if not paths:
        parser.error("give dataset files or --all")

    seen: set[str] = set()
    loaded = {}
    for path in paths:
        cases = load_cases(path)
        for case in cases:
            if case["id"] in seen:
                raise SystemExit(f"duplicate case id {case['id']}")
            seen.add(case["id"])
        loaded[path.stem] = cases
    print(f"{len(seen)} cases in {len(loaded)} datasets")
    if args.dry_run:
        return 0

    base_url = os.environ.get("MILES_EVAL_URL")
    if not base_url:
        raise SystemExit("set MILES_EVAL_URL to the service URL")
    report = [f"# Evaluation {dt.date.today().isoformat()}", ""]
    failed_sets = []
    for name, cases in loaded.items():
        passed = 0
        for case in cases:
            ok, reasons = score(case, run_case(case, base_url))
            passed += ok
            report.append(f"- {'PASS' if ok else 'FAIL'} {case['id']}" + ("" if ok else f": {'; '.join(reasons)}"))
        rate = passed / len(cases)
        threshold = THRESHOLDS.get(name, 1.0)
        report.append(f"\n**{name}: {passed}/{len(cases)} ({rate:.0%}), threshold {threshold:.0%}**\n")
        if rate < threshold:
            failed_sets.append(name)
    out = ROOT / "reports" / f"{dt.date.today().isoformat()}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"report: {out}")
    if failed_sets:
        print("below threshold:", ", ".join(failed_sets), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
