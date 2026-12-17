"""Read channel or thread messages for decision capture (004, research R-09)."""

from __future__ import annotations

MAX_MESSAGES = 200
DEFAULT_WINDOW_DAYS = 7


async def read_messages(team_id: str, channel_id: str, thread_id: str | None, since_iso: str | None) -> list[dict]:
    """Graph with the RSC permission ChannelMessage.Read.Group; skip messages already stored
    as Evidence; strip HTML; at most MAX_MESSAGES. Tasks T402, T406."""
    raise NotImplementedError("T402: channel reader")
