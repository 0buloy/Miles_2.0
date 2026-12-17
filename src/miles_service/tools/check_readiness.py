"""Executor for `check_readiness`. Contract: specs/000-platform/contracts/tools/check_readiness.json.

Resolves the milestone (code, exact name, then fuzzy; ambiguous -> options), runs
db/queries/milestone_readiness.sql, reads live Planner state, and applies
readiness.evaluate(). The model never computes the status.
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T303 (FR-RDY-001, FR-RDY-002)")
