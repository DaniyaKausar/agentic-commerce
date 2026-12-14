"""Groq tool-calling agent. Calls the FastAPI tools over REST.

Checkout is human-in-the-loop: the agent can only *request* checkout.
The actual /checkout call happens when the user presses Approve in the UI.
"""
import json
import os
from dotenv import load_dotenv
load_dotenv()

import httpx
from groq import Groq

BASE_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_STEPS = 5

SYSTEM_PROMPT = (
    "You are a shopping assistant for a small store. Always use the tools; "
    "never invent products, prices or ids. "
    "For search_products use a short keyword (1-2 words) such as 'running shoes', "
    "'headphones', 'backpacks', 'laptops'; put budgets in max_price, not in the query. "
    "Adding to cart needs a product id from search results. "
    "You cannot complete a purchase yourself: when the user wants to buy or check out, "
    "call request_checkout and tell them to press Approve. Keep replies short."
)

TOOLS = [
    {"type": "function", "function": {
        "name": "search_products",
        "description": "Search in-stock products by keyword, optional budget; sorted by rating.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "short keyword or category"},
            "max_price": {"type": "integer", "description": "max price in INR"},
            "limit": {"type": "integer"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "compare_products",
        "description": "Compare products by id and get the best rated one.",
        "parameters": {"type": "object", "properties": {
            "ids": {"type": "array", "items": {"type": "integer"}}},
            "required": ["ids"]}}},
    {"type": "function", "function": {
        "name": "add_to_cart",
        "description": "Add a product to the user's cart by product id.",
        "parameters": {"type": "object", "properties": {
            "product_id": {"type": "integer"}},
            "required": ["product_id"]}}},
    {"type": "function", "function": {
        "name": "view_cart",
        "description": "Show current cart items and total.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "request_checkout",
        "description": "Ask the user to approve checkout. Does NOT place the order.",
        "parameters": {"type": "object", "properties": {}}}},
]

_client = None


def get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq()  # reads GROQ_API_KEY from environment
    return _client


def call_tool(name: str, args: dict, user_id: str) -> dict:
    try:
        if name == "search_products":
            r = httpx.get(f"{BASE_URL}/search", params=args, timeout=10)
        elif name == "compare_products":
            ids = ",".join(str(i) for i in args["ids"])
            r = httpx.get(f"{BASE_URL}/compare", params={"ids": ids}, timeout=10)
        elif name == "add_to_cart":
            r = httpx.post(f"{BASE_URL}/cart/{user_id}/add/{args['product_id']}", timeout=10)
        elif name == "view_cart":
            r = httpx.get(f"{BASE_URL}/cart/{user_id}", timeout=10)
        elif name == "request_checkout":
            r = httpx.get(f"{BASE_URL}/cart/{user_id}", timeout=10)
            cart = r.json()
            if not cart["items"]:
                return {"error": "Cart is empty"}
            return {"status": "awaiting_user_approval", **cart}
        else:
            return {"error": f"unknown tool {name}"}
        if r.status_code >= 400:
            return {"error": r.json().get("detail", r.text)}
        return r.json()
    except (httpx.HTTPError, KeyError) as e:
        return {"error": str(e)}


def run_agent(messages: list, user_id: str = "u1") -> dict:
    """messages: chat history without system prompt (mutated in place).
    Returns {"reply", "tools_called", "checkout_requested"}."""
    tools_called, checkout_requested = [], False
    for _ in range(MAX_STEPS):
        resp = get_client().chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            tools=TOOLS, tool_choice="auto", temperature=0)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            reply = msg.content or ""
            messages.append({"role": "assistant", "content": reply})
            return {"reply": reply, "tools_called": tools_called,
                    "checkout_requested": checkout_requested}
        messages.append({
            "role": "assistant", "content": msg.content or "",
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name,
                                         "arguments": tc.function.arguments or "{}"}}
                           for tc in msg.tool_calls]})
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = call_tool(tc.function.name, args, user_id)
            tools_called.append(tc.function.name)
            if tc.function.name == "request_checkout" and "error" not in result:
                checkout_requested = True
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": json.dumps(result)})
    reply = "Sorry, I couldn't finish that request. Please try rephrasing."
    messages.append({"role": "assistant", "content": reply})
    return {"reply": reply, "tools_called": tools_called,
            "checkout_requested": checkout_requested}