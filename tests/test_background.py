"""Long turns answer fast and finish in the background; retries and restarts are handled;
state is durable in Azure (FR-PLT-021, CHK-29)."""

import asyncio
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from miles_service.background import FAILED, INTERRUPTED, WORKING, BackgroundReplies, MemoryTurnLog
from miles_service.config import ConfigError
from miles_service.state import make_storage

BICEP = (Path(__file__).resolve().parents[1] / "infra" / "main.bicep").read_text(encoding="utf-8")


class Reference:
    def get_continuation_activity(self):
        return "continuation"


class FakeContext:
    def __init__(self, activity_id="a1", reply_to_id=None, sink=None):
        self.activity = SimpleNamespace(id=activity_id, reply_to_id=reply_to_id,
                                        conversation=SimpleNamespace(id="conv-1"),
                                        get_conversation_reference=lambda: Reference())
        self.sink = sink if sink is not None else []
        self.counter = 0

    async def send_activity(self, reply):
        self.counter += 1
        self.sink.append(("send", reply))
        return SimpleNamespace(id=f"m{len(self.sink)}")

    async def update_activity(self, activity):
        self.sink.append(("update", activity.id, getattr(activity, "text", activity)))


class FakeAdapter:
    def __init__(self, sink):
        self.sink = sink

    async def continue_conversation(self, app_id, continuation, callback):
        await callback(FakeContext(sink=self.sink))


def replies(**kw):
    sink = []
    return BackgroundReplies(FakeAdapter(sink), "app", MemoryTurnLog(), **kw), sink


def run(coro):
    return asyncio.run(coro)


def test_fast_answer_is_sent_inline():
    bg, sink = replies(inline_s=1)

    async def go():
        ctx = FakeContext(sink=sink)

        async def work():
            return "answer"
        await bg.message(ctx, work)
    run(go())
    assert sink == [("send", "answer")]


def test_slow_answer_acknowledges_then_replaces_the_message():
    bg, sink = replies(inline_s=0.01)

    async def go():
        async def work():
            await asyncio.sleep(0.05)
            return "impact card"
        await bg.message(FakeContext(sink=sink), work)
        assert sink == [("send", WORKING)]          # the turn returned after the acknowledgement
        await bg.drain()
    run(go())
    assert sink[-1] == ("update", "m1", "impact card")
    assert bg.turn_log.rows["a1"]["status"] == "Done"


def test_failure_in_the_background_replaces_the_message_with_an_apology():
    bg, sink = replies(inline_s=0.01)

    async def go():
        async def work():
            await asyncio.sleep(0.05)
            raise RuntimeError("model down")
        await bg.message(FakeContext(sink=sink), work)
        await bg.drain()
    run(go())
    assert sink[-1] == ("update", "m1", FAILED)
    assert bg.turn_log.rows["a1"]["status"] == "Failed"


def test_teams_retry_does_not_start_a_second_run():
    bg, sink = replies(inline_s=1)
    calls = []

    async def go():
        async def work():
            calls.append(1)
            return "answer"
        await bg.message(FakeContext(sink=sink), work)
        await bg.message(FakeContext(sink=sink), work)   # same activity ID again
    run(go())
    assert len(calls) == 1 and sink == [("send", "answer")]


def test_card_button_returns_working_card_and_replaces_it_later():
    bg, sink = replies()

    async def go():
        async def work():
            await asyncio.sleep(0.01)
            return "result card"
        response = await bg.card_action(FakeContext(activity_id="inv-1", reply_to_id="card-9", sink=sink),
                                        work, "working card")
        assert response == "working card" and sink == []
        await bg.drain()
    run(go())
    assert sink == [("update", "card-9", "result card")]


def test_turns_cut_off_by_a_restart_are_closed():
    bg, sink = replies()

    async def go():
        await bg.turn_log.start("old", "conv-1", Reference())
        await bg.turn_log.acked("old", "m-old")
        bg.turn_log.rows["old"]["started_at"] -= timedelta(minutes=10)
        await bg.turn_log.start("new", "conv-1", Reference())
        return await bg.close_stale(datetime.now(timezone.utc))
    assert run(go()) == 1
    assert sink == [("update", "m-old", INTERRUPTED)]
    assert bg.turn_log.rows["old"]["status"] == "Interrupted" and bg.turn_log.rows["new"]["status"] == "Running"


def test_the_scheduler_action_has_only_the_fields_logic_apps_knows():
    """Logic Apps rejects an action with a field it doesn't know: retryPolicy belongs in inputs."""
    action = re.search(r"^        run_job: \{\n(.*?)^        \}", BICEP, re.MULTILINE | re.DOTALL).group(1)
    assert re.findall(r"^          (\w+):", action, re.MULTILINE) == ["type", "inputs"]
    assert re.findall(r"^            (\w+):", action, re.MULTILINE) == ["method", "uri", "authentication", "retryPolicy"]


def test_state_is_durable_in_azure():
    with pytest.raises(ConfigError, match="MILES_STATE_STORAGE_URL"):
        make_storage(SimpleNamespace(state_storage_url=""), env={"WEBSITE_SITE_NAME": "miles-app"})
    assert type(make_storage(SimpleNamespace(state_storage_url=""), env={})).__name__ == "MemoryStorage"
    class Token:
        async def get_token(self, *scopes, **kw):
            return SimpleNamespace(token="t", expires_on=0)

    blob = make_storage(SimpleNamespace(state_storage_url="https://x.blob.core.windows.net/"), credential=Token(), env={})
    assert type(blob).__name__ == "BlobStorage"
    assert "MILES_STATE_STORAGE_URL" in BICEP and "allowSharedKeyAccess: false" in BICEP
