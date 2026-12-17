"""Executor for `find_lessons`. Contract: specs/000-platform/contracts/tools/find_lessons.json.

Queries miles-lessons with the filter status eq 'Approved' in code. With a null
project_id (PM or deputy of any project) it searches all approved lessons.
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T207 (FR-KO-005)")
