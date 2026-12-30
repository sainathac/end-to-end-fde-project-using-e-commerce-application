from __future__ import annotations

import asyncio
import logging
from urllib.parse import urlparse

import chromadb

from config import CHROMA_URL

logger = logging.getLogger("rag")
COLLECTION = "products"
TOP_K = 5

_client = None


def _get_client():
    global _client
    if _client is None:
        parsed = urlparse(CHROMA_URL)
        _client = chromadb.HttpClient(
            host=parsed.hostname or "localhost",
            port=parsed.port or 8000,
        )
    return _client


def retrieve_sync(query: str, k: int = TOP_K) -> list[str]:
    """Return top-k product documents relevant to the query. Empty on any failure."""
    try:
        collection = _get_client().get_or_create_collection(COLLECTION)
        if collection.count() == 0:
            return []
        result = collection.query(query_texts=[query], n_results=k)
        documents = result.get("documents") or []
        return documents[0] if documents else []
    except Exception as e:  # noqa: BLE001 — RAG is optional: assistant works without it
        logger.warning("Chroma retrieval failed: %s", e)
        return []


async def retrieve(query: str, k: int = TOP_K) -> list[str]:
    return await asyncio.to_thread(retrieve_sync, query, k)
