import time

import httpx

from config import JUICE_SHOP_URL

CACHE_TTL_SECONDS = 60
_cache: dict = {"text": None, "fetched_at": 0.0}


async def _fetch_products() -> list[dict]:
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(f"{JUICE_SHOP_URL}/api/Products/")
        resp.raise_for_status()
        return resp.json()["data"]


def _serialize(products: list[dict]) -> str:
    return "\n".join(
        f"- {p['name']}: ${p['price']:.2f} (deluxe: ${p['deluxePrice']:.2f}) — {p['description']}"
        for p in products
    )


async def get_catalog() -> str:
    now = time.monotonic()
    if _cache["text"] is not None and now - _cache["fetched_at"] < CACHE_TTL_SECONDS:
        return _cache["text"]
    products = await _fetch_products()
    text = _serialize(products)
    _cache.update(text=text, fetched_at=now)
    return text
