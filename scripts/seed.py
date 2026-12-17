#!/usr/bin/env python3
"""Load the synthetic Phoenix/Unicorn fixtures (db/seed/) into SQL, Search and Planner (T023).

    python scripts/seed.py db/seed/ [--reset] [--roles roles.<tenant>.json]

--reset restores the demo baseline: deletes rows created after the baseline and the
Planner tasks Miles created during the demo (quickstart §8).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed_dir", type=Path)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--roles", type=Path, help="maps fixture users to this tenant's object IDs")
    args = parser.parse_args()
    fixtures = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(args.seed_dir.glob("*.json"))}
    print("Fixtures found:", ", ".join(fixtures) or "none")
    raise NotImplementedError("T023: insert projects, roles, records, links, lessons; create Planner tasks; index documents")


if __name__ == "__main__":
    main()
