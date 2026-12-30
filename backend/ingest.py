"""Ingest juice-shop product data into Chroma. Run: python ingest.py"""

import httpx

from config import JUICE_SHOP_URL
from rag import COLLECTION, _get_client


def _chunk(product: dict) -> str:
    return (
        f"{product['name']}\n"
        f"Price: ${product['price']:.2f} (deluxe: ${product['deluxePrice']:.2f})\n"
        f"{product['description']}"
    )


def main() -> None:
    resp = httpx.get(f"{JUICE_SHOP_URL}/api/Products/", timeout=15)
    resp.raise_for_status()
    products = resp.json()["data"]

    collection = _get_client().get_or_create_collection(COLLECTION)
    collection.upsert(
        ids=[f"product-{p['id']}" for p in products],
        documents=[_chunk(p) for p in products],
        metadatas=[
            {"name": p["name"], "price": p["price"], "deluxe_price": p["deluxePrice"]}
            for p in products
        ],
    )
    print(f"Upserted {len(products)} products into '{COLLECTION}' (count now {collection.count()})")


if __name__ == "__main__":
    main()
