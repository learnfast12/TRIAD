"""Tests for LLM JSON extraction (untrusted output) and the SSE event bus."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.agents.providers.live import _extract_json_object
from app.agents.stream import OrchestrationEventBus


# ---------- _extract_json_object ----------

def test_extracts_plain_json_object():
    assert _extract_json_object('{"a": 1}') == {"a": 1}


def test_extracts_from_json_code_fence():
    raw = 'Here you go:\n```json\n{"status": "ok", "n": [1, 2]}\n```\nDone.'
    assert _extract_json_object(raw) == {"status": "ok", "n": [1, 2]}


def test_extracts_from_unlabelled_code_fence():
    assert _extract_json_object('```\n{"k": "v"}\n```') == {"k": "v"}


def test_extracts_object_wrapped_in_prose():
    raw = 'Sure! The plan is {"total": 75000, "nested": {"x": 1}} as requested.'
    assert _extract_json_object(raw) == {"total": 75000, "nested": {"x": 1}}


def test_rejects_top_level_array():
    with pytest.raises(ValueError):
        _extract_json_object("[1, 2, 3]")


def test_rejects_non_json_text():
    with pytest.raises(json.JSONDecodeError):
        _extract_json_object("I cannot help with that.")


def test_rejects_truncated_json():
    with pytest.raises(json.JSONDecodeError):
        _extract_json_object('{"a": 1, "b": ')


# ---------- OrchestrationEventBus ----------

def test_subscriber_receives_published_envelope():
    async def scenario():
        bus = OrchestrationEventBus()
        q = bus.subscribe("evt-1")
        await bus.publish("evt-1", "agent_started", {"agent": "mastermind"})
        return q.get_nowait()

    msg = asyncio.run(scenario())
    assert msg["type"] == "agent_started"
    assert msg["event_id"] == "evt-1"
    assert msg["payload"] == {"agent": "mastermind"}
    assert "timestamp" in msg


def test_events_are_isolated_per_event_id():
    async def scenario():
        bus = OrchestrationEventBus()
        q_a = bus.subscribe("a")
        q_b = bus.subscribe("b")
        await bus.publish("a", "ping", {})
        return q_a.qsize(), q_b.qsize()

    assert asyncio.run(scenario()) == (1, 0)


def test_publish_without_subscribers_is_a_noop():
    asyncio.run(OrchestrationEventBus().publish("nobody", "ping", {}))


def test_unsubscribe_stops_delivery_and_cleans_up():
    async def scenario():
        bus = OrchestrationEventBus()
        q = bus.subscribe("evt")
        bus.unsubscribe("evt", q)
        await bus.publish("evt", "ping", {})
        return q.qsize(), "evt" in bus._subscribers

    assert asyncio.run(scenario()) == (0, False)


def test_full_queue_drops_oldest_message():
    async def scenario():
        bus = OrchestrationEventBus()
        q = bus.subscribe("evt")
        for i in range(101):  # queue maxsize is 100
            await bus.publish("evt", "tick", {"i": i})
        first = q.get_nowait()
        return q.qsize(), first["payload"]["i"]

    size, first_i = asyncio.run(scenario())
    assert size == 99          # 100 retained, one just consumed
    assert first_i == 1        # message 0 was dropped
