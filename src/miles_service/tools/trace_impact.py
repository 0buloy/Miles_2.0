"""Executor for `trace_impact`. Contract: specs/000-platform/contracts/tools/trace_impact.json.

Runs db/queries/trace_impact.sql (max_depth default 3, at most 5), converts the rows
to readable chains, merges live Planner state for tasks, attaches sources, and adds
project link-health gaps (db/queries/link_health.sql counts).
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T103 (FR-IMP-004, FR-IMP-005, FR-IMP-007)")
