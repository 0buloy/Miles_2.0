"""Executor for `match_requirements`. Contract: specs/000-platform/contracts/tools/match_requirements.json.

Hybrid search over miles-records (type = Requirement, project filter in code).
`confident` = top score >= settings.match_confident_score and clearly above the second.
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T101 (FR-IMP-002)")
