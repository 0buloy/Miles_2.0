"""Prompt Shields: the second layer against prompt injection (FR-PLT-018, research R-19).

The first layer is the "documents are data" rule: untrusted text is wrapped and the
model can only propose (content_guard.py, Constitution II and III). This layer asks
Foundry's Prompt Shields, before the model sees anything, whether

- the user's own message tries to break Miles's rules (a jailbreak), and
- an email, chat message or document carries hidden instructions (an indirect attack).

A flagged user message always stops the turn before the model runs. For a flagged
document, MILES_SHIELD_MODE decides:

- ``flag`` (default): the document still reaches the model, marked as flagged in the
  context block, and the PM sees a ``suspected_injection`` gap naming the source. A
  client email that carries an attack often also carries the real request, and the
  model can only propose, so the PM still gets the analysis and decides.
- ``withhold``: the document is replaced by a one-line notice. Safer, but a false
  positive hides a real request until the PM opens the source.
- ``off``: no screening (local development only).

**Screened once, when it arrives.** Emails, documents and staged kickoff files are
screened when Miles stores them (intake, ingestion, kickoff staging; again when a file
changes), and the verdict is stored with them (`evidence.screening`,
`kickoff_document.screening`). A turn passes those verdicts as `prescreened` and only
screens the user's message and items without a stored verdict, such as channel messages
read for decision capture. A 100-page proposal is screened once, not on every question.

If Prompt Shields can't be reached, the turn goes on with the first layer only and a
``screening_unavailable`` gap. A stored verdict of ``unavailable`` is screened again on
the next turn that uses the item. The model still cannot write, so failing open here never
lets an attack change a record; it only loses the second opinion.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

log = logging.getLogger(__name__)

API_VERSION = "2024-09-01"
SCOPE = "https://cognitiveservices.azure.com/.default"
# Service limits per call [VERIFY] R-19: check the current Prompt Shields quotas.
MAX_PROMPT_CHARS = 10_000
MAX_DOCUMENTS_PER_CALL = 5
MAX_TOTAL_CHARS = 10_000

CLEAN, FLAGGED, UNAVAILABLE = "clean", "flagged", "unavailable"   # stored verdicts

WITHHELD = "[Withheld: Prompt Shields flagged this content as a possible prompt injection. Open the source to read it.]"


class ShieldClient(Protocol):
    async def shield(self, user_prompt: str, documents: list[str]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class Screening:
    prompt_attack: bool = False
    flagged_sources: frozenset[str] = frozenset()
    available: bool = True
    errors: tuple[str, ...] = field(default=())

    def gaps(self) -> list[dict[str, str]]:
        gaps = []
        if self.prompt_attack:
            gaps.append({"kind": "suspected_injection",
                         "detail": "Your message was flagged by Prompt Shields as an attempt to change Miles's rules; nothing was run."})
        if self.flagged_sources:
            names = ", ".join(sorted(self.flagged_sources))
            gaps.append({"kind": "suspected_injection",
                         "detail": f"Prompt Shields flagged hidden instructions in {names}; they were not followed."})
        if not self.available:
            gaps.append({"kind": "screening_unavailable",
                         "detail": "Prompt Shields could not be reached; the content was checked by Miles's own rules only."})
        return gaps


class PromptShields:
    """Calls ``{endpoint}/contentsafety/text:shieldPrompt`` with the service's managed identity.

    `endpoint` is the Foundry account endpoint (https://<account>.cognitiveservices.azure.com).
    The service identity needs the Cognitive Services User role on the account (infra/main.bicep).
    """

    def __init__(self, endpoint: str, credential: Any, timeout_s: float = 5.0):
        self.url = f"{endpoint.rstrip('/')}/contentsafety/text:shieldPrompt?api-version={API_VERSION}"
        self.credential = credential            # azure.identity.aio credential
        self.timeout_s = timeout_s

    async def shield(self, user_prompt: str, documents: list[str]) -> dict[str, Any]:
        import aiohttp

        token = await self.credential.get_token(SCOPE)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout_s)) as session:
            async with session.post(
                self.url,
                json={"userPrompt": user_prompt, "documents": documents},
                headers={"Authorization": f"Bearer {token.token}"},
            ) as response:
                response.raise_for_status()
                return await response.json()


def _chunks(text: str, size: int) -> list[str]:
    return [text[i:i + size] for i in range(0, len(text), size)] or [""]


def _batches(untrusted: list[tuple[str, str, str]]) -> list[list[tuple[str, str]]]:
    """Split documents into calls that stay inside the per-call limits: [(source, chunk), ...]."""
    pieces = [(source, chunk) for _, source, text in untrusted
              for chunk in _chunks(text, MAX_TOTAL_CHARS // MAX_DOCUMENTS_PER_CALL)]
    batches: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    total = 0
    for source, chunk in pieces:
        if current and (len(current) == MAX_DOCUMENTS_PER_CALL or total + len(chunk) > MAX_TOTAL_CHARS):
            batches.append(current)
            current, total = [], 0
        current.append((source, chunk))
        total += len(chunk)
    if current:
        batches.append(current)
    return batches


async def screen(client: ShieldClient | None, user_text: str, untrusted: list[tuple[str, str, str]],
                 prescreened: dict[str, str] | None = None) -> Screening:
    """Screen the user's message and the untrusted items without a stored verdict. Never raises.

    `prescreened` maps a source code to its stored verdict (clean | flagged | unavailable).
    """
    prescreened = prescreened or {}
    flagged: set[str] = {source for source, verdict in prescreened.items() if verdict == FLAGGED}
    if client is None:
        return Screening(flagged_sources=frozenset(flagged))
    todo = [item for item in untrusted if prescreened.get(item[1]) not in (CLEAN, FLAGGED)]
    if not todo and not user_text:
        return Screening(flagged_sources=frozenset(flagged))
    prompt_attack = False
    errors: list[str] = []
    batches = _batches(todo) or [[]]
    for index, batch in enumerate(batches):
        prompt = user_text[:MAX_PROMPT_CHARS] if index == 0 else ""   # [VERIFY] R-19: empty prompt accepted
        try:
            result = await client.shield(prompt, [chunk for _, chunk in batch])
        except Exception as exc:  # outage, throttling, timeout: fail open to layer one (module docstring)
            errors.append(type(exc).__name__)
            continue
        if index == 0 and (result.get("userPromptAnalysis") or {}).get("attackDetected"):
            prompt_attack = True
        for (source, _), analysis in zip(batch, result.get("documentsAnalysis") or []):
            if analysis.get("attackDetected"):
                flagged.add(source)
    if errors:
        log.warning("prompt_shields_unavailable", extra={"errors": ",".join(errors)})
    return Screening(prompt_attack, frozenset(flagged), available=not errors, errors=tuple(errors))


async def screen_document(client: ShieldClient | None, source: str, text: str) -> str:
    """Screen one item when it is stored; returns the verdict to store with it."""
    if client is None:
        return UNAVAILABLE
    result = await screen(client, "", [("Document", source, text)])
    if not result.available:
        return UNAVAILABLE
    return FLAGGED if source in result.flagged_sources else CLEAN


def blocked_answer(screening: Screening) -> dict[str, Any]:
    """The answer when the user's own message is flagged. Built in code; the model never ran."""
    return {
        "answer": "I didn't run that request because it looked like an attempt to change how I work. "
                  "Nothing was proposed or changed. Please ask again in your own words.",
        "confidence": "none",
        "sources": [],
        "gaps": screening.gaps(),
        "next_step": "none",
        "proposal_code": None,
    }
