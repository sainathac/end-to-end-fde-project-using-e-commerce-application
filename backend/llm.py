import json
from collections.abc import AsyncIterator

import httpx

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL


async def stream_llm(messages: list[dict]) -> AsyncIterator[str]:
    payload = {"model": LLM_MODEL, "messages": messages, "stream": True}
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=60) as client, client.stream(
        "POST",
        f"{LLM_BASE_URL}/chat/completions",
        json=payload,
        headers=headers,
    ) as resp:
        if resp.status_code != 200:
            body = await resp.aread()
            raise RuntimeError(f"LLM returned {resp.status_code}: {body[:200]!r}")
        async for line in resp.aiter_lines():
            line = line.strip()
            if not line.startswith("data: "):
                continue
            data = line[6:]
            if data == "[DONE]":
                break
            obj = json.loads(data)
            if "error" in obj:
                raise RuntimeError(str(obj["error"]))
            choices = obj.get("choices") or [{}]
            delta = choices[0].get("delta") or {}
            content = delta.get("content")
            if content:
                yield content
