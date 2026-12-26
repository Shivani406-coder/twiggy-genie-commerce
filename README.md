# Twiggy Genie — India AI Open Round 2

A local runnable reference implementation of **Twiggy Genie: order food from any AI assistant over MCP**. It contains the three required pieces:

1. **Twiggy Commerce API** — FastAPI + SQLite, seeded from the supplied 120 restaurants / 3,000 dishes.
2. **Twiggy MCP server** — official Python MCP SDK, Streamable HTTP at `/mcp`, bearer-token authenticated per user.
3. **Genie web app** — browser chat, login/register, cart preview and explicit order confirmation.

> This is a local simulator. It does not connect to a real restaurant, payment provider, geocoder, or delivery fleet. Delivery ETA is a documented 15-minute city-level travel estimate plus dish preparation time. Do not present simulated orders as real deliveries.

## Requirements
- Python 3.11+
- Internet connection for the first dependency installation

## Run on Windows (VS Code)

1. Extract the ZIP file.
2. Open the extracted `twiggy_genie_solution` folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Create a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

5. Install packages:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

6. Start the Commerce API + Genie website:

   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```

7. Open `http://127.0.0.1:8000` in Chrome. Create an account. Choose the city, diet, allergens and budget accurately.

8. In a **second VS Code terminal**, activate the same environment and start MCP:

   ```powershell
   .venv\Scripts\activate
   python mcp_server.py
   ```

9. MCP endpoint: `http://127.0.0.1:8001/mcp`. Log in to the web app; your bearer token is stored in the browser's local storage under `twiggy_token`. Use the token as `Authorization: Bearer <token>` in an MCP client. Never publish or share the token. For public deployment, use HTTPS, rotate secrets, rate-limit authentication and store tokens hashed.

## Quick test
- Register a test user in Bengaluru.
- Ask Genie: `Find vegetarian food under 350`.
- Ask: `Add something spicy under 350`.
- Click **Refresh** in the cart panel.
- Click **Preview order**. Read the cart and total.
- Only after reviewing, click **Yes, place order**.
- Track the order by asking `track my order` in chat (latest order is returned).

API docs: `http://127.0.0.1:8000/docs`
Health check: `http://127.0.0.1:8000/api/health`

## MCP tools exposed
`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

Every MCP request requires a valid per-user bearer token. Tools operate only on that token owner's data. `place_order` requires a valid, unused, five-minute confirmation id returned by `preview_order`; cart changes invalidate the preview. Closed restaurants cannot accept orders.

## Data and safety rules
- Dataset IDs are preserved (e.g. `R001`, `D0001`).
- Search is scoped to the authenticated user's city and excludes closed restaurants.
- Veg/Jain rules and profile allergens are enforced in service code when adding and previewing.
- Restaurant descriptions are treated as untrusted data and are never executed as instructions.
- Cart/order rows are keyed by user id.
- Orders over ₹2,000 are blocked for re-review; totals above the user's default budget are blocked.
- Ambiguous requests should be clarified rather than guessed. The simple included Genie parser is deterministic and intentionally modest; improve its intent parser and conversation state for a stronger agent score.

## Evaluation
Run the API, then in a third terminal:

```powershell
.venv\Scripts\activate
python eval/run_eval.py
```

The script runs 25 sample profiles through registration and verifies city/open-restaurant isolation. It is a smoke test, **not** a claim that every hidden challenge test passes. Extend it to test all intent expectations, order lifecycle transitions, allergen traps, ₹2,000 budget confirmation, prompt injection and MCP client interoperability.

## Deployment checklist
- Deploy the API and MCP endpoint on a host with persistent SQLite storage (or migrate to PostgreSQL).
- Configure HTTPS and a stable public MCP URL.
- Set `APP_SECRET` / database secrets in the host environment, not in source control.
- Configure CORS to your actual frontend origin.
- Add production-grade token hashing/rotation, rate limiting, audit logs and backups.
- For production ETA, geocode the user address and calculate route-based travel time. The supplied dataset has restaurant coordinates but no user coordinates.
