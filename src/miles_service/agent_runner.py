"""Run one turn with the Foundry agent (000-platform plan, steps 4–8; research R-07, R-15).

The Microsoft Agent Framework (MAF) runs the loop: it calls the published Foundry
prompt agent through the Responses API, runs the function tools it asks for, retries,
and emits OpenTelemetry spans. The agent's model, instructions and tool declarations
stay in Foundry (`scripts/publish_agent.py`).

Every tool call goes through `ToolGate`, a MAF function middleware that hands it to
`ToolRegistry.execute` with the caller taken from the verified Teams activity. The
model never supplies the caller, and the registry checks role and project on every call
(Constitution III). The local tool functions themselves refuse to run, so a tool can't
be reached without the gate.

Before the model sees anything, Prompt Shields screens the user's message and the
untrusted content (guardrails.py, FR-PLT-018).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from agent_framework import FunctionInvocationContext, FunctionMiddleware, FunctionTool, MiddlewareFailure

from . import content_guard, guardrails
from .cards import SAFE_FALLBACK, AnswerInvalid, merge_gaps, validate_answer
from .identity import Caller, Role
from .tools import READ_ONLY_TOOLS, ALL_TOOLS, ToolContext, ToolRegistry

log = logging.getLogger(__name__)

CTX_KEY = "miles_tool_context"
COUNTER_KEY = "miles_tool_counter"

GUARDRAIL_FALLBACK: dict[str, Any] = {
    "answer": "Foundry's safety filter stopped this request. Nothing was proposed or changed.",
    "confidence": "none",
    "sources": [],
    "gaps": [{"kind": "blocked_by_guardrail",
              "detail": "The model's content filter (jailbreak, indirect attack or harmful content) blocked the run."}],
    "next_step": "none",
    "proposal_code": None,
}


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
    prescreened: dict[str, str] = field(default_factory=dict)  # source -> stored Prompt Shields verdict


@dataclass
class TurnResult:
    answer: dict[str, Any]
    response_id: str | None
    tool_calls: int
    raw: Any = field(default=None, repr=False)   # the MAF AgentResponse, for Foundry evaluators (eval/foundry_eval.py)


def allowed_tools_for(turn: TurnInput) -> frozenset[str]:
    """Members and System never get propose_changes (FR-IMP-009, 005 plan)."""
    role = turn.caller.role_in(turn.project_id)
    return ALL_TOOLS if role in (Role.PM, Role.DEPUTY_PM) else READ_ONLY_TOOLS


def context_block(turn: TurnInput, flagged: frozenset[str] = frozenset()) -> str:
    """Descriptive context written by code. The model is told this is the only truth about the caller."""
    role = turn.caller.role_in(turn.project_id)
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
    if flagged:
        lines.append(f"flagged_by_prompt_shields: {', '.join(sorted(flagged))}")
    lines.append("</context>")
    return "\n".join(lines)


def build_input(turn: TurnInput, flagged: frozenset[str] = frozenset(),
                withhold: bool = False) -> tuple[str, list[content_guard.Flag]]:
    """The model input, and the instruction-like text found by code.

    `flagged` are sources Prompt Shields flagged; with `withhold` their text is replaced
    by a notice. Code flags are taken from the original text either way.
    """
    flags: list[content_guard.Flag] = []
    parts = [context_block(turn, flagged)]
    for kind, source, text in turn.untrusted:
        flags += content_guard.flag_instructions(source, text)
        shown = guardrails.WITHHELD if withhold and source in flagged else text
        parts.append(content_guard.wrap(kind, source, shown))
    if turn.user_text:
        parts.append(turn.user_text)
    return "\n\n".join(parts), flags


class _Counter:
    def __init__(self) -> None:
        self.n = 0


class ToolGate(FunctionMiddleware):
    """Every tool call runs here, with the caller injected by code (Constitution III).

    It never calls the next handler: `ToolRegistry.execute` validates the arguments,
    checks role and project, and runs the executor. A call without a caller context
    fails the whole run (closed), instead of running as nobody.
    """

    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    async def process(self, context: FunctionInvocationContext, call_next: Any) -> None:
        kwargs = context.kwargs or {}
        ctx = kwargs.get(CTX_KEY)
        if not isinstance(ctx, ToolContext):
            raise MiddlewareFailure("Tool call without a caller context")
        arguments = context.arguments
        if hasattr(arguments, "model_dump"):
            arguments = arguments.model_dump()
        result = await self.registry.execute(context.function.name, json.dumps(dict(arguments or {})), ctx)
        counter = kwargs.get(COUNTER_KEY)
        if isinstance(counter, _Counter):
            counter.n += 1
        context.result = json.dumps(result)


def _refuse(**_: Any) -> Any:
    raise RuntimeError("Miles tools run only through ToolGate")


def tool_stubs(registry: ToolRegistry) -> list[FunctionTool]:
    """Local stand-ins for the function tools declared on the published agent.

    MAF matches the model's function calls to these by name; ToolGate answers them.
    """
    return [
        FunctionTool(name=name, description=contract.get("description", ""), func=_refuse,
                     input_model=contract["parameters"])
        for name, contract in sorted(registry.contracts.items())
    ]


def foundry_agent(settings: Any, credential: Any, registry: ToolRegistry, agent_name: str | None = None) -> Any:
    """The published Foundry prompt agent, run by MAF with the ToolGate (research R-07)."""
    from agent_framework.foundry import FoundryAgent

    return FoundryAgent(
        project_endpoint=settings.foundry_project_endpoint,
        agent_name=agent_name or settings.agent_name,
        agent_version=settings.agent_version or None,   # pin in production; empty = latest [VERIFY] R-07
        credential=credential,
        tools=tool_stubs(registry),
        middleware=[ToolGate(registry)],
        function_invocation_configuration={"max_iterations": settings.max_tool_rounds},
    )


def is_guardrail_block(exc: BaseException) -> bool:
    """A Foundry content-filter block (RAI policy on the deployment, infra/main.bicep)."""
    text = f"{type(exc).__name__} {exc}".lower()
    return any(key in text for key in ("content_filter", "content management policy", "responsibleaipolicyviolation"))


class AgentRunner:
    def __init__(
        self,
        agent: Any,
        tools: ToolRegistry,
        response_schema: dict[str, Any],
        services: Any = None,
        settings: Any = None,
        shield: guardrails.ShieldClient | None = None,
        fast_agent: Any = None,
    ):
        self.agent = agent                    # MAF agent: FoundryAgent in production, see foundry_agent()
        self.fast_agent = fast_agent          # optional: the same agent on a cheaper model, for job turns (R-04)
        self.tools = tools
        self.response_schema = response_schema
        self.services = services
        self.settings = settings
        self.shield = shield
        self.shield_mode = getattr(settings, "shield_mode", "flag") if settings is not None else "flag"

    def _agent_for(self, turn: TurnInput) -> Any:
        return self.fast_agent if self.fast_agent is not None and turn.surface == "job" else self.agent

    @staticmethod
    def _continue_from(response_id: str | None) -> dict[str, Any] | None:
        # MAF maps a Responses ID given as conversation_id to previous_response_id.
        return {"conversation_id": response_id} if response_id else None

    async def run(self, turn: TurnInput) -> TurnResult:
        screening = await guardrails.screen(
            self.shield if self.shield_mode != "off" else None, turn.user_text, turn.untrusted, turn.prescreened
        )
        if screening.prompt_attack:
            log.warning("prompt_attack_blocked", extra={"correlation_id": turn.correlation_id})
            return TurnResult(guardrails.blocked_answer(screening), None, 0)

        text, flags = build_input(turn, screening.flagged_sources, withhold=self.shield_mode == "withhold")
        ctx = ToolContext(
            caller=turn.caller, project_id=turn.project_id, surface=turn.surface,
            correlation_id=turn.correlation_id, allowed_tools=allowed_tools_for(turn),
            services=self.services, settings=self.settings, flags=flags,
        )
        counter = _Counter()
        kwargs = {CTX_KEY: ctx, COUNTER_KEY: counter}
        agent = self._agent_for(turn)
        try:
            response = await agent.run(text, function_invocation_kwargs=kwargs,
                                       options=self._continue_from(turn.previous_response_id))
            validated = await self._validated_answer(agent, response, kwargs)
        except Exception as exc:  # model or service outage: nothing proposed or changed (000 edge cases)
            if is_guardrail_block(exc):
                log.warning("guardrail_block", extra={"correlation_id": turn.correlation_id})
                return TurnResult(json.loads(json.dumps(GUARDRAIL_FALLBACK)), None, counter.n)
            log.exception("agent_turn_failed", extra={"correlation_id": turn.correlation_id})
            return TurnResult(dict(SAFE_FALLBACK), None, 0)
        if validated is None:
            return TurnResult(dict(SAFE_FALLBACK), None, counter.n)
        answer, final = validated
        extra = content_guard.gaps_for(flags) + screening.gaps()
        return TurnResult(merge_gaps(answer, extra), final.response_id, counter.n, raw=final)

    async def _validated_answer(self, agent: Any, response: Any, kwargs: dict[str, Any]) -> tuple[dict[str, Any], Any] | None:
        """Validate the final output; retry once with the error (research R-15, CHK-12)."""
        try:
            return validate_answer(response.text, self.response_schema), response
        except AnswerInvalid as exc:
            retry = await agent.run(
                f"Your last output did not match the response schema ({exc}). Return only the corrected JSON object.",
                function_invocation_kwargs=kwargs,
                options=self._continue_from(response.response_id),
            )
            try:
                return validate_answer(retry.text, self.response_schema), retry
            except AnswerInvalid:
                return None
