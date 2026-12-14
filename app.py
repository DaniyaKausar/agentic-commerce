"""Streamlit chat UI for the Agentic Commerce Assistant.

Deploy-ready: starts the FastAPI tool server inside the same process (only if it
is not already running locally), and gives every visitor their own cart.
"""
import socket
import threading
import time
import uuid

import httpx
import streamlit as st
import uvicorn

from agent import BASE_URL, run_agent

API_PORT = 8000
MAX_MSGS = 20  # soft per-session limit for the public demo

st.set_page_config(page_title="Agentic Commerce Assistant", page_icon="🛒")


def _port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


@st.cache_resource
def start_api() -> bool:
    """Start the FastAPI tool server in a background thread (once per process)."""
    if _port_open(API_PORT):  # already running (local dev with uvicorn)
        return True
    from main import app as api
    server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=API_PORT,
                                           log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(40):
        if _port_open(API_PORT):
            return True
        time.sleep(0.25)
    return False


if not start_api():
    st.error("Could not start the tool API. Please refresh.")
    st.stop()

st.title("🛒 Agentic Commerce Assistant")
st.caption("AI shopping agent (Groq tool-calling + FastAPI). Sample catalog, mock payment.")

ss = st.session_state
ss.setdefault("messages", [])   # LLM history
ss.setdefault("display", [])    # (role, text, tools)
ss.setdefault("pending", False)
ss.setdefault("count", 0)
USER_ID = ss.setdefault("uid", uuid.uuid4().hex[:8])  # one cart per visitor

for role, text, tools in ss.display:
    with st.chat_message(role):
        st.write(text)
        if tools:
            st.caption("Tools used: " + ", ".join(tools))

prompt = st.chat_input("e.g. Find running shoes under 4000")
if prompt and ss.count >= MAX_MSGS:
    st.info(f"Demo limit reached ({MAX_MSGS} messages per session). Refresh the page to start over.")
elif prompt:
    ss.count += 1
    ss.display.append(("user", prompt, []))
    ss.messages.append({"role": "user", "content": prompt})
    with st.spinner("Thinking..."):
        try:
            out = run_agent(ss.messages, USER_ID)
            ss.display.append(("assistant", out["reply"], out["tools_called"]))
            ss.pending = out["checkout_requested"]
        except Exception as e:
            ss.display.append(("assistant", f"Error: {e}", []))
    st.rerun()

if ss.pending:
    cart = httpx.get(f"{BASE_URL}/cart/{USER_ID}", timeout=10).json()
    st.warning(f"Checkout needs your approval. Total: ₹{cart['total']}")
    for p in cart["items"]:
        st.write(f"- {p['name']} (₹{p['price']})")
    c1, c2 = st.columns(2)
    if c1.button("✅ Approve & pay (mock)"):
        resp = httpx.post(f"{BASE_URL}/checkout/{USER_ID}", timeout=10)
        if resp.status_code == 200:
            r = resp.json()
            msg = f"Order {r['order_id']} placed. Total ₹{r['total']}."
        else:
            msg = f"Checkout failed: {resp.json().get('detail', resp.text)}"
        ss.display.append(("assistant", msg, []))
        ss.messages.append({"role": "assistant", "content": msg})
        ss.pending = False
        st.rerun()
    if c2.button("❌ Cancel"):
        msg = "Checkout cancelled."
        ss.display.append(("assistant", msg, []))
        ss.messages.append({"role": "assistant", "content": msg})
        ss.pending = False
        st.rerun()