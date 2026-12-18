"""Long turns: answer fast, finish in the background (FR-PLT-021).

Teams waits only a few seconds for the bot's HTTP reply, but a change-impact answer can
take up to 45 s (NFR-PLT-01). So every agent turn runs as a task:

1. If it finishes within `inline_s` (3 s), the answer is sent in the turn as usual.
2. Otherwise Miles sends a short "Working on it…" message at once, returns, and the task
   goes on. When it ends, the answer **replaces** that message (update activity) through
   a proactive call, so the chat shows one message, not two.
3. Card buttons (Action.Execute) work the same way: the invoke returns a "working" card
   at once, and the result replaces the card later.

Teams retries a message it thinks went unanswered. `TurnLog.start()` records each
activity ID once, across instances (SQL table `agent_turn`), so a retry never starts a
second run. If the service restarts in the middle of a task, the turn stays `Running`;
the `expire` job closes turns older than `stale_after` and replaces their "Working on
it…" message with "That was interrupted, please ask again" (`close_stale`).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Protocol

log = logging.getLogger(__name__)

WORKING = "Working on it… I'll update this message when I'm done."
INTERRUPTED = "Sorry, that request was interrupted before I finished. Nothing was proposed or changed. Please ask again."
FAILED = "Sorry, I couldn't finish that. Nothing was proposed or changed. Please try again."


@dataclass
class PendingTurn:
    activity_id: str
    conversation_id: str
    reference: Any                 # ConversationReference (serialised JSON in SQL)
    ack_activity_id: str | None
    started_at: datetime


class TurnLog(Protocol):
    async def start(self, activity_id: str, conversation_id: str, reference: Any) -> bool:
        """Record a new turn as Running. False if this activity ID was seen before (a retry)."""
    async def acked(self, activity_id: str, ack_activity_id: str) -> None: ...
    async def finish(self, activity_id: str, status: str) -> None: ...      # Done | Failed | Interrupted
    async def running_before(self, cutoff: datetime) -> list[PendingTurn]: ...


class MemoryTurnLog:
    """For tests and local development. Production uses SqlTurnLog (one row per activity)."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}

    async def start(self, activity_id: str, conversation_id: str, reference: Any) -> bool:
        if activity_id in self.rows:
            return False
        self.rows[activity_id] = {"conversation_id": conversation_id, "reference": reference, "ack": None,
                                  "status": "Running", "started_at": datetime.now(timezone.utc)}
        return True

    async def acked(self, activity_id: str, ack_activity_id: str) -> None:
        self.rows[activity_id]["ack"] = ack_activity_id

    async def finish(self, activity_id: str, status: str) -> None:
        self.rows[activity_id]["status"] = status

    async def running_before(self, cutoff: datetime) -> list[PendingTurn]:
        return [PendingTurn(aid, r["conversation_id"], r["reference"], r["ack"], r["started_at"])
                for aid, r in self.rows.items() if r["status"] == "Running" and r["started_at"] < cutoff]


class SqlTurnLog:
    """`agent_turn` in Azure SQL (db/schema.sql). `start` is an INSERT that fails on the
    primary key for a retried activity. Task T035."""

    async def start(self, activity_id: str, conversation_id: str, reference: Any) -> bool:
        raise NotImplementedError("T035: INSERT agent_turn")

    async def acked(self, activity_id: str, ack_activity_id: str) -> None:
        raise NotImplementedError("T035: UPDATE agent_turn.ack_activity_id")

    async def finish(self, activity_id: str, status: str) -> None:
        raise NotImplementedError("T035: UPDATE agent_turn.status, finished_at")

    async def running_before(self, cutoff: datetime) -> list[PendingTurn]:
        raise NotImplementedError("T035: SELECT running turns started before cutoff")


Work = Callable[[], Awaitable[Any]]          # returns the reply: an Activity (card) or text


class BackgroundReplies:
    def __init__(self, adapter: Any, app_id: str, turn_log: TurnLog, inline_s: float = 3.0,
                 timeout_s: float = 120.0, stale_after: timedelta = timedelta(minutes=5)):
        self.adapter = adapter               # CloudAdapter: continue_conversation(app_id, activity, callback)
        self.app_id = app_id
        self.turn_log = turn_log
        self.inline_s = inline_s
        self.timeout_s = timeout_s
        self.stale_after = stale_after
        self._tasks: set[asyncio.Task[Any]] = set()   # keep references so tasks aren't collected

    async def message(self, context: Any, work: Work) -> None:
        """A chat message: reply inline if fast, else acknowledge and finish later."""
        activity = context.activity
        reference = activity.get_conversation_reference()
        if not await self.turn_log.start(activity.id, activity.conversation.id, reference):
            log.info("duplicate_activity_ignored", extra={"activity_id": activity.id})
            return
        task = asyncio.ensure_future(self._bounded(work))
        done, _ = await asyncio.wait({task}, timeout=self.inline_s)
        if done:
            reply, status = self._outcome(task)
            await context.send_activity(reply)
            await self.turn_log.finish(activity.id, status)
            return
        ack = await context.send_activity(WORKING)
        await self.turn_log.acked(activity.id, ack.id)
        self._keep(self._deliver(activity.id, reference, ack.id, task))

    async def card_action(self, context: Any, work: Work, working_card: Any) -> Any:
        """A card button (Action.Execute): return the working card now; replace it when done.

        The return value is the invoke response the handler gives back to Teams."""
        activity = context.activity
        reference = activity.get_conversation_reference()
        if not await self.turn_log.start(activity.id, activity.conversation.id, reference):
            return working_card
        card_message_id = activity.reply_to_id
        await self.turn_log.acked(activity.id, card_message_id)
        self._keep(self._deliver(activity.id, reference, card_message_id, asyncio.ensure_future(self._bounded(work))))
        return working_card

    async def close_stale(self, now: datetime | None = None) -> int:
        """The expire job: turns cut off by a restart get a closing message (FR-PLT-021)."""
        cutoff = (now or datetime.now(timezone.utc)) - self.stale_after
        closed = 0
        for turn in await self.turn_log.running_before(cutoff):
            await self._send(turn.reference, turn.ack_activity_id, INTERRUPTED)
            await self.turn_log.finish(turn.activity_id, "Interrupted")
            closed += 1
        return closed

    async def drain(self) -> None:
        """Wait for running tasks (tests, and graceful shutdown)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    # ------------------------------------------------------------------

    async def _bounded(self, work: Work) -> Any:
        return await asyncio.wait_for(work(), timeout=self.timeout_s)

    @staticmethod
    def _outcome(task: asyncio.Future[Any]) -> tuple[Any, str]:
        exc = task.exception()
        if exc is not None:
            log.error("background_turn_failed", exc_info=exc)
            return FAILED, "Failed"
        return task.result(), "Done"

    def _keep(self, coro: Awaitable[Any]) -> None:
        task = asyncio.ensure_future(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _deliver(self, activity_id: str, reference: Any, replace_id: str | None, task: asyncio.Future[Any]) -> None:
        await asyncio.wait({task})
        reply, status = self._outcome(task)
        try:
            await self._send(reference, replace_id, reply)
        except Exception:
            log.exception("background_delivery_failed", extra={"activity_id": activity_id})
            status = "Failed"
        await self.turn_log.finish(activity_id, status)

    async def _send(self, reference: Any, replace_id: str | None, reply: Any) -> None:
        async def callback(turn_context: Any) -> None:
            if replace_id:
                activity = _as_activity(reply)
                activity.id = replace_id
                try:
                    await turn_context.update_activity(activity)
                    return
                except Exception:   # the message was deleted, or can't be updated: send a new one
                    log.info("update_failed_sending_new", extra={"replace_id": replace_id})
            await turn_context.send_activity(reply)

        await self.adapter.continue_conversation(self.app_id, reference.get_continuation_activity(), callback)


def _as_activity(reply: Any) -> Any:
    if isinstance(reply, str):
        from microsoft_agents.activity import Activity, ActivityTypes

        return Activity(type=ActivityTypes.message, text=reply)
    return reply
