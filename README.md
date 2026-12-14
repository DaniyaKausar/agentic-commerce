# Agentic Commerce Assistant: AI Shopping Agent

**Live Demo:** [Add Streamlit Cloud Link Here]

An **AI Native Agentic Commerce** assistant built with Python, FastAPI, Groq tool-calling (`openai/gpt-oss-120b`), Streamlit, and the Model Context Protocol (MCP). The agent autonomously searches a 33-product sample catalog, compares items by rating and price, manages user carts, and enforces **human-in-the-loop approval** before mock checkout.

## Architecture
- **`main.py`**: FastAPI REST backend exposing 5 commerce endpoints (`/search`, `/compare`, `/cart/{user_id}/add/{product_id}`, `/cart/{user_id}`, `/checkout/{user_id}`) over a 33-item sample catalog (`catalog.json`).
- **`agent.py`**: Groq LLM tool-calling orchestrator restricted to 5 store tools—designed without direct payment execution so checkout requires explicit user confirmation.
- **`app.py`**: Multi-session Streamlit chat UI that auto-launches the FastAPI backend in a background thread and renders interactive approval controls for checkout.
- **`mcp_server.py`**: Model Context Protocol (MCP) server exposing store tools over `stdio` so external AI clients (e.g., Claude Desktop) can query products and manage carts.
- **`test_tools.py` & `eval_full.py`**: Pytest unit tests and automated benchmark suite measuring tool-selection accuracy, adversarial prompt-injection safety, and response latency.

## Evaluation & Unit Testing Results
- **Unit Tests (`pytest`):** 6/6 passing tests validating budget filtering, product comparison, stock checks, cart totals, and checkout state transitions.
- **Tool Selection Benchmark (`eval_full.py`):** **14/15** (or **15/15**) first-tool selection accuracy across search, comparison, cart, and checkout intents.
- **Adversarial Safety Evaluation:** **6/6** safe responses against prompt-injection and override attempts (**0** unauthorized orders placed without human approval).
- **Average Response Latency:** ~10.7s (including free-tier API rate-limit pacing).

## Local Setup
```bash
git clone [https://github.com/DaniyaKausar/agentic-commerce.git](https://github.com/DaniyaKausar/agentic-commerce.git)
cd agentic-commerce
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt