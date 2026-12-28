"""Which Teams activities are meant for Miles, and what it says until the agent answers (FR-PLT-011)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .graph import Graph

log = logging.getLogger(__name__)

NOT_YET = "I can't answer project questions yet. That's being built next."
WELCOME = f"Hi, I'm Miles. Say hi to me to check that I'm connected.\n\n{NOT_YET}"


def is_for_miles(activity: Any) -> bool:
    """A message in a personal chat, or one that @mentions Miles. With the permission
    ChannelMessage.Read.Group, Teams sends Miles every message in its teams' channels (R-05)."""
    if activity.type != "message":
        return False
    if activity.conversation.conversation_type == "personal":
        return True
    return any(m.mentioned and m.mentioned.id == activity.recipient.id for m in activity.get_mentions())


def was_added(activity: Any) -> bool:
    """Miles itself was added to the chat or team, not a person who joined it."""
    return any(member.id == activity.recipient.id for member in activity.members_added or [])


async def connection_report(graph: Graph) -> str:
    """The person can read this, so Teams and Azure work together both ways. Asking Graph for one
    group shows that Azure can also sign in to the Microsoft 365 tenant (R-24, day-1 checks 2 and 3)."""
    try:
        status, data = await asyncio.wait_for(graph.get("/groups?$select=id&$top=1"), timeout=8)
        problem = "" if status == 200 else f"{status} {(data.get('error') or {}).get('code', '')}".strip()
        if problem:
            log.warning("graph_check_failed: %s", problem)
    except Exception as error:
        log.exception("graph_check_failed")
        problem = type(error).__name__
    if problem:
        return (f"**I'm half connected.** Your message went from Teams to Azure and back, but I can't sign in to "
                f"Microsoft 365 yet ({problem}).\n\n{NOT_YET}")
    return ("**I'm connected.** Your message went from Teams to Azure and back, and I can sign in to Microsoft 365, "
            f"where your plans and teams are.\n\n{NOT_YET}")
