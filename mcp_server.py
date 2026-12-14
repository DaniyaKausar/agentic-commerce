"""MCP server for the Agentic Commerce Assistant.

Exposes the store as Model Context Protocol tools, so any MCP-compatible agent
(e.g. Claude Desktop) can search, compare and fill a cart.
Checkout is human-in-the-loop: the agent can only REQUEST it.

Run (stdio):   python mcp_server.py
Inspect:       mcp dev mcp_server.py
NOTE: never print() to stdout here - stdio transport uses it for the protocol.
"""
from fastapi import HTTPException
from mcp.server.fastmcp import FastMCP

import main as store  # reuses the same catalog + business logic as the REST API

mcp = FastMCP("agentic-commerce")
USER_ID = "mcp_user"


def _safe(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except HTTPException as e:
        return {"error": e.detail}


@mcp.tool()
def search_products(query: str, max_price: int | None = None, limit: int = 5) -> list | dict:
    """Search in-stock products by short keyword (e.g. 'running shoes'), optional max price in INR. Sorted by rating."""
    return _safe(store.search_products, query=query, max_price=max_price, limit=limit)


@mcp.tool()
def compare_products(ids: list[int]) -> dict:
    """Compare products by id and return the best rated one."""
    return _safe(store.compare_products, ids=",".join(str(i) for i in ids))


@mcp.tool()
def add_to_cart(product_id: int) -> dict:
    """Add a product (by id from search results) to the cart."""
    return _safe(store.add_to_cart, USER_ID, product_id)


@mcp.tool()
def view_cart() -> dict:
    """Show cart items and total."""
    return _safe(store.view_cart, USER_ID)


@mcp.tool()
def request_checkout() -> dict:
    """Ask the human to approve checkout. This does NOT place an order."""
    cart = store.view_cart(USER_ID)
    if not cart["items"]:
        return {"error": "Cart is empty"}
    return {"status": "awaiting_user_approval",
            "message": "A human must approve this purchase in the store UI. The agent cannot pay.",
            **cart}


if __name__ == "__main__":
    mcp.run()  # stdio transport