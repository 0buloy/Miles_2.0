#!/usr/bin/env python3
"""Traceability gate (Constitution VI and VIII).

Checks, for every feature folder in specs/:
  1. Every FR / NFR / SC defined in spec.md has a row in the Traceability table of tasks.md.
  2. Every row names at least one check (EV-* or CHK-*), and every row ID is defined in spec.md.
  3. Every EV-* named exists in eval/datasets/*.jsonl, and every CHK-* exists in eval/checks.md.
  4. Every evaluation case's fr_refs exist in some spec, and every case is used by some tasks.md.
  5. Every user story states its PM (or PMO) steps, and there are at most 3.

Exit code 0 when all pass, 1 otherwise. Standard library only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQ_ID = r"(?:NFR|FR|SC)-[A-Z]+-\d+"
DEFINED = re.compile(rf"^- \*\*({REQ_ID})\*\*", re.MULTILINE)
ROW = re.compile(rf"^\| ({REQ_ID}) \|(.*)\|(.*)\|\s*$", re.MULTILINE)
CHECK_ID = re.compile(r"\b(EV-[A-Z]+-\d+|CHK-\d+)\b")
STORY = re.compile(r"^### User Story (\d+)", re.MULTILINE)
STEPS = re.compile(r"\*\*PMO? steps\*\*: (\d+)")
MAX_PM_STEPS = 3


def load_eval_ids() -> dict[str, list[str]]:
    cases: dict[str, list[str]] = {}
    for path in sorted((ROOT / "eval" / "datasets").glob("*.jsonl")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            case = json.loads(line)
            if case["id"] in cases:
                raise SystemExit(f"{path.name}:{n}: duplicate case id {case['id']}")
            cases[case["id"]] = case.get("fr_refs", [])
    return cases


def load_check_ids() -> set[str]:
    text = (ROOT / "eval" / "checks.md").read_text(encoding="utf-8")
    return set(re.findall(r"^### (CHK-\d+)\s*$", text, re.MULTILINE))


def story_errors(feature: str, spec: str) -> list[str]:
    errors = []
    starts = [m.start() for m in STORY.finditer(spec)] + [len(spec)]
    for i, match in enumerate(STORY.finditer(spec)):
        block = spec[starts[i] : starts[i + 1]]
        block = block.split("\n## ", 1)[0]
        steps = STEPS.search(block)
        if not steps:
            errors.append(f"{feature}: User Story {match.group(1)} does not state its PM steps")
        elif int(steps.group(1)) > MAX_PM_STEPS:
            errors.append(f"{feature}: User Story {match.group(1)} takes {steps.group(1)} PM steps (max {MAX_PM_STEPS})")
    return errors


def main() -> int:
    errors: list[str] = []
    eval_cases = load_eval_ids()
    check_ids = load_check_ids()
    all_defined: set[str] = set()
    used_checks: set[str] = set()
    features = sorted(p for p in (ROOT / "specs").iterdir() if p.is_dir())

    for folder in features:
        spec_path, tasks_path = folder / "spec.md", folder / "tasks.md"
        if not spec_path.exists() or not tasks_path.exists():
            errors.append(f"{folder.name}: spec.md and tasks.md are both required")
            continue
        spec = spec_path.read_text(encoding="utf-8")
        tasks = tasks_path.read_text(encoding="utf-8")
        defined = DEFINED.findall(spec)
        dupes = {d for d in defined if defined.count(d) > 1}
        errors += [f"{folder.name}: {d} defined twice" for d in sorted(dupes)]
        all_defined.update(defined)

        rows = {m.group(1): CHECK_ID.findall(m.group(3)) for m in ROW.finditer(tasks)}
        for req in defined:
            if req not in rows:
                errors.append(f"{folder.name}: {req} has no row in tasks.md Traceability")
            elif not rows[req]:
                errors.append(f"{folder.name}: {req} names no EV-* or CHK-* check")
        for req, checks in rows.items():
            if req not in defined:
                errors.append(f"{folder.name}: tasks.md row {req} is not defined in spec.md")
            for check in checks:
                used_checks.add(check)
                if check.startswith("EV-") and check not in eval_cases:
                    errors.append(f"{folder.name}: {req} names {check}, which is not in eval/datasets")
                if check.startswith("CHK-") and check not in check_ids:
                    errors.append(f"{folder.name}: {req} names {check}, which is not in eval/checks.md")
        errors += story_errors(folder.name, spec)

    for case_id, refs in sorted(eval_cases.items()):
        for ref in refs:
            if ref not in all_defined:
                errors.append(f"eval: {case_id} refers to {ref}, which no spec defines")
        if case_id not in used_checks:
            errors.append(f"eval: {case_id} is not used by any tasks.md Traceability row")
    for check in sorted(check_ids - used_checks):
        errors.append(f"eval/checks.md: {check} is not used by any tasks.md Traceability row")

    if errors:
        print("Traceability check FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(
        f"Traceability check passed: {len(features)} features, {len(all_defined)} requirements, "
        f"{len(eval_cases)} evaluation cases, {len(check_ids)} checks."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
