"""Run one turn with the Foundry agent (000-platform plan, steps 4–8).

Uses the Responses API on the project's OpenAI client (azure-ai-projects 2.x):
the agent is referenced by name, and every `function_call` it emits is executed
here by the ToolRegistry with the caller injected (Constitution III).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

from . import content_guard
from .cards import SAFE_FALLBACK, AnswerInvalid, merge_gaps, validate_answer
from .identity import Caller, Role
from .tools import READ_ONLY_TOOLS, ALL_TOOLS, ToolContext, ToolRegistry

log = logging.getLogger(__name__)


class ResponsesClient(Protocol):
    """The `responses` part of AsyncOpenAI, as returned by AIProjectClient.get_openai_client()."""

    async def create(self, **kwargs: Any) -> Any: ...


@dataclass
class TurnInput:
    caller: Caller
    project_id: str | None
    project_name: str
    surface: str                                 # personal | channel | groupChat | email | job
    user_text: str
    correlation_id: str
    previous_response_id: str | None = None
    untrusted: list[tuple[str, str, str]] = field(default_factory=list)   # (kind, source, text)
    confirmed_codes: list[str] = field(default_factory=list)
    pm_choice: str | None = None                 # "new" | "none" from the match card
    task: str | None = None                      # e.g. "suggest_links" for the digest job


@dataclass
class TurnResult:
    answer: dict[str, Any]
    response_id: str | None
    tool_calls: int


def allowed_tools_for(turn: TurnInput) -> frozenset[str]:
    """Members, PMO and System never get propose_changes (FR-IMP-009, 005 plan)."""
    role = turn.caller.role_in(turn.project_id)
    return ALL_TOOLS if role in (Role.PM, Role.DEPUTY_PM) else READ_ONLY_TOOLS


def context_block(turn: TurnInput) -> str:
    """Descriptive context written by code. The model is told this is the only truth about the caller."""
    role = turn.caller.role_in(turn.project_id)
    if role is None and Role.PMO in turn.caller.org_roles:
        role = Role.PMO
    lines = [
        "<context>",
        f"caller: {turn.caller.display_name}",
        f"role: {role.value if role else 'none'}",
        f"project: {turn.project_id or 'none'} ({turn.project_name})",
        f"surface: {turn.surface}",
    ]
    if turn.confirmed_codes:
        lines.append(f"confirmed_codes: {', '.join(turn.confirmed_codes)}")
    if turn.pm_choice:
        lines.append(f"pm_choice: {turn.pm_choice}")
    if turn.task:
        lines.append(f"task: {turn.task}")
    lines.append("</context>")
    return "\n".join(lines)


def build_input(turn: TurnInput) -> tuple[list[dict[str, Any]], list[content_guard.Flag]]:
    flags: list[content_guard.Flag] = []
    parts = [context_block(turn)]
    for kind, source, text in turn.untrusted:
        flags += content_guard.flag_instructions(source, text)
        parts.append(content_guard.wrap(kind, source, text))
    if turn.user_text:
        parts.append(turn.user_text)
    return [{"role": "user", "content": "\n\n".join(parts)}], flags


class AgentRunner:
    def __init__(
        self,
        responses: ResponsesClient,
        agent_name: str,
        tools: ToolRegistry,
        response_schema: dict[str, Any],
        max_tool_rounds: int = 8,
        services: Any = None,
        settings: Any = None,
    ):
        self.responses = responses
        self.agent_ref = {"agent_reference": {"name": agent_name, "type": "agent_reference"}}
        self.tools = tools
        self.response_schema = response_schema
        self.max_tool_rounds = max_tool_rounds
        self.services = services
        self.settings = settings

    async def _create(self, input_items: list[dict[str, Any]], previous_response_id: str | None) -> Any:
        return await self.responses.create(
            input=input_items, previous_response_id=previous_response_id, extra_body=self.agent_ref
        )

    async def run(self, turn: TurnInput) -> TurnResult:
        input_items, flags = build_input(turn)
        ctx = ToolContext(
            caller=turn.caller, project_id=turn.project_id, surface=turn.surface,
            correlation_id=turn.correlation_id, allowed_tools=allowed_tools_for(turn),
            services=self.services, settings=self.settings, flags=flags,
        )
        try:
            response = await self._create(input_items, turn.previous_response_id)
            calls = 0
            for _ in range(self.max_tool_rounds):
                function_calls = [item for item in response.output if getattr(item, "type", None) == "function_call"]
                if not function_calls:
                    break
                outputs = []
                for call in function_calls:
                    calls += 1
                    result = await self.tools.execute(call.name, call.arguments, ctx)
                    outputs.append({"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(result)})
                response = await self._create(outputs, response.id)
            else:
                log.warning("tool_round_limit", extra={"correlation_id": turn.correlation_id})
                return TurnResult(dict(SAFE_FALLBACK), None, calls)

            answer = await self._validated_answer(response)
        except Exception:  # model or service outage: nothing proposed or changed (000 edge cases)
            log.exception("agent_turn_failed", extra={"correlation_id": turn.correlation_id})
            return TurnResult(dict(SAFE_FALLBACK), None, 0)
        if answer is None:
            return TurnResult(dict(SAFE_FALLBACK), None, calls)
        answer, response = answer
        return TurnResult(merge_gaps(answer, content_guard.gaps_for(flags)), response.id, calls)

    async def _validated_answer(self, response: Any) -> tuple[dict[str, Any], Any] | None:
        """Validate the final output; retry once with the error (research R-15, CHK-12)."""
        try:
            return validate_answer(response.output_text, self.response_schema), response
        except AnswerInvalid as exc:
            retry = await self._create(
                [{"role": "user", "content": f"Your last output did not match the response schema ({exc}). "
                                             "Return only the corrected JSON object."}],
                response.id,
            )
            try:
                return validate_answer(retry.output_text, self.response_schema), retry
            except AnswerInvalid:
                return None
