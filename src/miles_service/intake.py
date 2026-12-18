"""Email intake from the shared mailbox (FR-PLT-015, 001 US2)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping


def project_for_recipients(recipients: Iterable[str], project_by_address: Mapping[str, str]) -> str | None:
    """Map To/Cc addresses to exactly one project; None if zero or several match."""
    matches = {project_by_address[a.strip().lower()] for a in recipients if a.strip().lower() in project_by_address}
    return matches.pop() if len(matches) == 1 else None


async def poll_once() -> dict[str, int]:
    """Read unread mail in the intake mailbox, store Email evidence (dedup on internetMessageId)
    with its Prompt Shields verdict (guardrails.screen_document, FR-PLT-018), start the 001
    flow for matched mail, move unmatched mail to 'Unmatched'. Task T018."""
    raise NotImplementedError("T018: intake poll")
