"""Executor for `get_records`. Contract: specs/000-platform/contracts/tools/get_records.json.

Reads records by code or type from SQL. Task records are enriched with live Planner
state (planner.py), which is returned but never stored (Constitution I).
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T012 (FR-PLT-005)")
