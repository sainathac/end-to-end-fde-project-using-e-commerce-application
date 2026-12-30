import time

import catalog as catalog_module

PRODUCTS = [
    {
        "name": "Apple Juice (1000ml)",
        "price": 1.99,
        "deluxePrice": 0.99,
        "description": "The all-time classic.",
    },
    {
        "name": "Orange Juice (1000ml)",
        "price": 2.99,
        "deluxePrice": 2.49,
        "description": "Made from oranges.",
    },
]


def test_serialize():
    text = catalog_module._serialize(PRODUCTS)
    assert "- Apple Juice (1000ml): $1.99 (deluxe: $0.99) — The all-time classic." in text
    assert "- Orange Juice (1000ml): $2.99 (deluxe: $2.49) — Made from oranges." in text


async def test_get_catalog_caches(monkeypatch):
    calls = 0

    async def fake_fetch():
        nonlocal calls
        calls += 1
        return PRODUCTS

    monkeypatch.setattr(catalog_module, "_fetch_products", fake_fetch)
    monkeypatch.setattr(catalog_module, "_cache", {"text": None, "fetched_at": 0.0})

    first = await catalog_module.get_catalog()
    second = await catalog_module.get_catalog()
    assert first == second
    assert calls == 1

    catalog_module._cache["fetched_at"] = time.monotonic() - 61
    await catalog_module.get_catalog()
    assert calls == 2
