"""Executor for `list_change_log`. Contract: specs/000-platform/contracts/tools/list_change_log.json.

Runs db/queries/change_log.sql, pairs reverts with what they revert, and computes the
scope delta from before_after in code.
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T601 (FR-CHG-001 … FR-CHG-004)")
