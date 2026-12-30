import json

import pytest
from fastapi.testclient import TestClient

import app as app_module

client = TestClient(app_module.app)

CATALOG = "- Apple Juice (1000ml): $1.99 (deluxe: $0.99) — The all-time classic."


@pytest.fixture(autouse=True)
def disable_rag(monkeypatch):
    async def empty_retrieve(query, k=5):
        return []

    monkeypatch.setattr(app_module, "retrieve", empty_retrieve)


async def fake_get_catalog() -> str:
    return CATALOG


async def fake_stream_llm(messages):
    assert messages[0]["role"] == "system"
    assert CATALOG in messages[0]["content"]
    yield "Hello "
    yield "there!"


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_chat_streams_sse_envelope(monkeypatch):
    monkeypatch.setattr(app_module, "get_catalog", fake_get_catalog)
    monkeypatch.setattr(app_module, "stream_llm", fake_stream_llm)

    resp = client.post(
        "/chat",
        json={"messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    lines = [l for l in resp.text.splitlines() if l.startswith("data: ")]
    payloads = [json.loads(l[6:]) for l in lines if l[6:] != "[DONE]"]
    contents = [
        p["choices"][0]["delta"]["content"]
        for p in payloads
        if "choices" in p and "delta" in p["choices"][0]
    ]
    assert "".join(contents) == "Hello there!"
    assert any(
        p.get("choices", [{}])[0].get("finish_reason") == "stop" for p in payloads
    )
    assert lines[-1] == "data: [DONE]"


def test_chat_llm_failure_emits_error(monkeypatch):
    async def failing_stream_llm(messages):
        raise RuntimeError("boom")
        yield  # pragma: no cover

    monkeypatch.setattr(app_module, "get_catalog", fake_get_catalog)
    monkeypatch.setattr(app_module, "stream_llm", failing_stream_llm)

    resp = client.post(
        "/chat",
        json={"messages": [{"role": "user", "content": "hi"}]},
    )
    assert '"error"' in resp.text
    assert "LLM API is not reachable" in resp.text
    assert resp.text.rstrip().endswith("data: [DONE]")


def test_chat_catalog_failure_emits_error(monkeypatch):
    async def failing_catalog():
        raise RuntimeError("down")

    monkeypatch.setattr(app_module, "get_catalog", failing_catalog)

    resp = client.post(
        "/chat",
        json={"messages": [{"role": "user", "content": "hi"}]},
    )
    assert "Product catalog unavailable" in resp.text
    assert resp.text.rstrip().endswith("data: [DONE]")


def test_chat_includes_rag_context_in_prompt(monkeypatch):
    rag_chunk = "Eggfruit Juice (500ml)\nPrice: $8.99 (deluxe: $8.99)\nNow with even more exotic flavour."
    seen = {}

    async def fake_retrieve(query, k=5):
        assert "eggfruit" in query.lower()
        return [rag_chunk]

    async def capturing_stream_llm(messages):
        seen.update(system=messages[0]["content"])
        yield "ok"

    monkeypatch.setattr(app_module, "get_catalog", fake_get_catalog)
    monkeypatch.setattr(app_module, "retrieve", fake_retrieve)
    monkeypatch.setattr(app_module, "stream_llm", capturing_stream_llm)

    resp = client.post(
        "/chat",
        json={"messages": [{"role": "user", "content": "Tell me about the eggfruit juice"}]},
    )
    assert resp.status_code == 200
    assert "store index" in seen["system"]
    assert rag_chunk in seen["system"]


def test_chat_without_rag_context_omits_section(monkeypatch):
    seen = {}

    async def capturing_stream_llm(messages):
        seen.update(system=messages[0]["content"])
        yield "ok"

    monkeypatch.setattr(app_module, "get_catalog", fake_get_catalog)
    monkeypatch.setattr(app_module, "stream_llm", capturing_stream_llm)

    resp = client.post(
        "/chat",
        json={"messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 200
    assert "store index" not in seen["system"]
