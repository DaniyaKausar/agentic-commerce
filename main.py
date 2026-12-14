"""Agentic Commerce Assistant - tool API (FastAPI). Catalog is a mock/sample dataset."""
import json
import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException

app = FastAPI(title="Agentic Commerce Tools")
CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text())
CARTS: dict[str, list[int]] = {}  # user_id -> list of product ids


def find(pid: int):
    return next((p for p in CATALOG if p["id"] == pid), None)


@app.get("/search")
def search_products(query: str, max_price: int | None = None, limit: int = 5):
    q = query.lower()
    hits = [p for p in CATALOG
            if (q in p["name"].lower() or q in p["category"].lower())
            and p["in_stock"]
            and (max_price is None or p["price"] <= max_price)]
    hits.sort(key=lambda p: -p["rating"])
    return hits[:limit]


@app.get("/compare")
def compare_products(ids: str):
    """ids: comma separated, e.g. 1,2,3"""
    try:
        products = [find(int(i)) for i in ids.split(",")]
    except ValueError:
        raise HTTPException(400, "ids must be comma separated integers")
    if any(p is None for p in products):
        raise HTTPException(404, "One or more product ids not found")
    best = max(products, key=lambda p: (p["rating"], -p["price"]))
    return {"products": products, "best_rated": best["name"]}


@app.post("/cart/{user_id}/add/{product_id}")
def add_to_cart(user_id: str, product_id: int):
    p = find(product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    if not p["in_stock"]:
        raise HTTPException(400, "Product out of stock")
    CARTS.setdefault(user_id, []).append(product_id)
    return {"cart": [find(i) for i in CARTS[user_id]]}


@app.get("/cart/{user_id}")
def view_cart(user_id: str):
    items = [find(i) for i in CARTS.get(user_id, [])]
    return {"items": items, "total": sum(p["price"] for p in items)}


@app.post("/checkout/{user_id}")
def checkout(user_id: str):
    """Mock payment. Called only after the user approves in the UI."""
    items = [find(i) for i in CARTS.get(user_id, [])]
    if not items:
        raise HTTPException(400, "Cart is empty")
    total = sum(p["price"] for p in items)
    CARTS[user_id] = []
    return {
        "order_id": f"ORD-{uuid.uuid4().hex[:8].upper()}",
        "status": "paid (mock payment)",
        "total": total,
        "items": items,
    }