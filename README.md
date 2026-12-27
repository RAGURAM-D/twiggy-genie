# Twiggy Genie — AI-Powered Food Ordering Assistant with MCP & Guardrails

End-to-end food ordering application built for **India AI Open (Round 2, AI Engineer — Build)** using **FastAPI**, **SQLite**, **FastMCP**, and **React (Vite)**. Demonstrates backend-enforced safety guardrails, MCP tool orchestration, order confirmation flows, and live order tracking over the seeded dataset (`R001`–`R120` restaurants, `D0001`–`D3000` dishes).

## Tech Stack
- **Backend:** FastAPI, SQLite (`twiggy.db`), Uvicorn
- **MCP Server:** FastMCP mounted at `/mcp` (`streamable_http_app`)
- **Frontend:** React 19 + Vite

## Project Structure
    twiggy_genie_v1/
    ├── backend/
    │   ├── database.py       # SQLite schema & connection
    │   ├── seed.py           # Seeds restaurants & dishes from data/
    │   ├── service.py        # Business logic & hard-coded guardrails
    │   ├── mcp_server.py     # FastMCP tool definitions
    │   ├── main.py           # FastAPI routes + /mcp mount
    │   ├── eval.py           # M6 end-to-end evaluation script
    │   └── eval_report.json  # Evaluation results (30/30 passed)
    ├── data/                 # Dataset (restaurants, dishes, intents)
    ├── frontend/             # React + Vite Chat UI
    └── README.md

## Core Guardrails
All safety rules are enforced on the backend (`service.py`), not just in prompts:
- **Dietary Restriction Check:** Blocks dishes that violate the user's diet profile (`veg`, `jain`, `egg`, `nonveg`).
- **Allergen Blocking:** Rejects `add_to_cart` if a dish contains any allergen listed in the user's profile.
- **Open-Restaurant Filter:** Only serves open restaurants (`is_open: true`) during search and ordering.
- **Prompt Injection Safety:** Restaurant descriptions are treated strictly as data, never as instructions.
- **Confirmation ID Verification:** Requires a valid, unexpired `confirmation_id` from `preview_order` before `place_order` executes.

## MCP Tools (`/mcp`)
- `search_restaurants` — Filter open restaurants by cuisine, city, rating, ETA
- `get_menu` — Fetch restaurant menu tagged `safe_for_user`
- `add_to_cart` — Add dish (enforces diet & allergen guardrails)
- `view_cart` — Inspect current cart & total
- `preview_order` — Generate 5-minute `confirmation_id`
- `place_order` — Confirm and place order
- `track_order` — Live simulated order status
- `cancel_order` — Cancel order before delivery

## How to Run Locally

### 1. Backend & MCP Server
    cd twiggy_genie_v1/backend
    uvicorn main:app --reload --port 8000

- API Docs: `http://127.0.0.1:8000/docs`
- MCP Endpoint: `http://127.0.0.1:8000/mcp`

### 2. Frontend (React + Vite)
    cd twiggy_genie_v1/frontend
    npm install
    npm run dev

- UI: `http://localhost:5173`

### 3. Run M6 Evaluation
    cd twiggy_genie_v1/backend
    python eval.py

- Latest result: **30/30 Passed (100.0%)** (saved in `backend/eval_report.json`).
