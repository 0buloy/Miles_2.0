"""Executor for `search_project_knowledge`. Contract: specs/000-platform/contracts/tools/search_project_knowledge.json.

Azure AI Search query on miles-content with the filter `project_id eq '<ctx.project_id>'`
added in code. Results are returned as excerpts with evidence codes; they are untrusted
content and the agent instructions say so.
"""

from __future__ import annotations

from typing import Any

from . import ToolContext


async def run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    raise NotImplementedError("T012 (FR-PLT-005)")
