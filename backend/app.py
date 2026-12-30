import json
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from catalog import get_catalog
from llm import stream_llm
from rag import retrieve

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("assistant")

MAX_HISTORY_MESSAGES = 20

app = FastAPI(title="Juice Shop AI Assistant")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]


def build_system_prompt(catalog: str, rag_context: list[str]) -> str:
    rag_section = ""
    if rag_context:
        details = "\n".join(f"- {doc}" for doc in rag_context)
        rag_section = f"""
Relevant product details retrieved from the store index:
{details}
Use these details to answer the customer's product question precisely.
"""
    return f"""You are the product and pricing assistant of the OWASP Juice Shop online store.
Answer questions about products and prices ONLY from the catalog and retrieved details below. Never invent products, prices or descriptions.

Rules:
- Use the exact prices from the catalog; mention both regular and deluxe price when relevant.
- For comparisons (cheapest, most expensive, price ranges) compute the answer from the catalog.
- If the catalog does not contain the answer, say you could not find it.
- Greetings and small talk get a brief friendly reply, then offer to help with products or prices.
- Keep replies concise and friendly. Stay on topic: store products and pricing.
{rag_section}
Catalog (name: regular price (deluxe price) — description):
{catalog}"""


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


DONE = "data: [DONE]\n\n"


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/chat")
async def chat(req: ChatRequest) -> StreamingResponse:
    async def generate():
        try:
            catalog = await get_catalog()
        except Exception:  # noqa: BLE001 — SSE boundary: any failure becomes a widget error event
            yield _sse({"error": "Product catalog unavailable"})
            yield DONE
            return

        last_user_message = next(
            (m.content for m in reversed(req.messages) if m.role == "user"), ""
        )
        rag_context = await retrieve(last_user_message) if last_user_message else []
        logger.info("RAG retrieved %d chunks for query: %r", len(rag_context), last_user_message[:60])

        messages = (
            [{"role": "system", "content": build_system_prompt(catalog, rag_context)}]
            + [m.model_dump() for m in req.messages[-MAX_HISTORY_MESSAGES:]]
        )
        try:
            async for delta in stream_llm(messages):
                yield _sse({"choices": [{"delta": {"content": delta}}]})
        except Exception:  # noqa: BLE001 — SSE boundary: any failure becomes a widget error event
            yield _sse({"error": "LLM API is not reachable"})
            yield DONE
            return

        yield _sse({"choices": [{"finish_reason": "stop"}]})
        yield DONE

    return StreamingResponse(generate(), media_type="text/event-stream")
