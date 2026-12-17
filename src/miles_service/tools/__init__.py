"""Tool registry: the only way the model reaches data (Constitution III).

Every call: tool allowed in this turn -> arguments validated against the full
contract -> project must be the conversation's resolved project -> authorize()
for the caller -> executor. The caller is injected here; the model never
supplies it (x-miles.injected_context).
"""

from __future__ import annotations

import importlib
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from ..contracts import ArgumentError, validate_arguments
from ..identity import AccessDenied, Action, Caller, authorize
from ..records import LinkRuleError

log = logging.getLogger(__name__)

READ_ONLY_TOOLS = frozenset({
    "search_project_knowledge", "get_records", "match_requirements", "trace_impact",
    "check_readiness", "find_lessons", "list_change_log",
})
ALL_TOOLS = READ_ONLY_TOOLS | {"propose_changes"}


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ToolContext:
    caller: Caller
    project_id: str | None                 # resolved in code for this conversation
    surface: str                           # personal | channel | groupChat | email | job
    correlation_id: str
    allowed_tools: frozenset[str] = ALL_TOOLS
    services: Any = None                   # sql, search, planner clients (wired in app.py)
    settings: Any = None
    flags: list[Any] = field(default_factory=list)


Executor = Callable[[dict[str, Any], ToolContext], Awaitable[dict[str, Any]]]


def _error(code: str, message: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message}}


class ToolRegistry:
    def __init__(self, contracts: dict[str, dict[str, Any]], executors: dict[str, Executor] | None = None):
        missing = ALL_TOOLS - set(contracts)
        extra = set(contracts) - ALL_TOOLS
        if missing or extra:
            raise ValueError(f"Contracts and tools differ: missing={sorted(missing)} extra={sorted(extra)}")
        self.contracts = contracts
        self.executors = executors or {
            name: importlib.import_module(f"{__name__}.{name}").run for name in sorted(ALL_TOOLS)
        }

    async def execute(self, name: str, raw_arguments: str, ctx: ToolContext) -> dict[str, Any]:
        if name not in self.contracts or name not in ctx.allowed_tools:
            return _error("access_denied", f"The tool {name!r} is not available here.")
        contract = self.contracts[name]
        try:
            args = json.loads(raw_arguments or "{}")
            validate_arguments(contract, args)
            self._authorize(name, contract, args, ctx)
            result = await self.executors[name](args, ctx)
        except AccessDenied as exc:
            log.warning("tool_denied", extra={"tool": name, "correlation_id": ctx.correlation_id, "reason": str(exc)})
            return _error("access_denied", "You don't have access to that project or action.")
        except (ArgumentError, LinkRuleError, json.JSONDecodeError) as exc:
            return _error("validation_error", str(exc))
        except ToolError as exc:
            return _error(exc.code, str(exc))
        except NotImplementedError as exc:
            return _error("unavailable", f"Not built yet ({exc}).")
        log.info("tool_ok", extra={"tool": name, "correlation_id": ctx.correlation_id})
        return result

    @staticmethod
    def _authorize(name: str, contract: dict[str, Any], args: dict[str, Any], ctx: ToolContext) -> None:
        project_id = args.get("project_id")
        if project_id is None:
            if name != "find_lessons":
                raise AccessDenied("A project is required.")
            authorize(ctx.caller, None, Action.READ_SHARED_LESSONS)
            return
        if ctx.project_id is not None and project_id != ctx.project_id:
            raise AccessDenied("Tools may only use this conversation's project.")
        action = Action.PROPOSE if contract["x-miles"]["access"] == "pm" else Action.READ
        authorize(ctx.caller, project_id, action)
