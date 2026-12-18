# Playcrate CRM

A local wholesale toy-business CRM with a warm paper-and-ink interface inspired by the Playcrate screenshots. It includes a morning dashboard, searchable shops and buyers, a heat-filtered deal pipeline, deal list, order book, toy catalog, and a persistent SQLite database.

## Run it

```bash
cd playcrate-crm
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the CRM, or [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for interactive API documentation. The app creates a SQLite database in the operating system's temporary directory and loads sample shops, toys, deals, and orders when starting with an empty database. Set `TOY_CRM_DATABASE` to use a different SQLite file.

## Use the CRM through MCP

The stdio MCP server exposes tools to read and manage clients, deals, orders, and catalog toys, as well as read the dashboard and pipeline. It talks to the same SQLite database as the web app; the web server does not need to be running.

1. Create the project's `.venv` and install dependencies as shown in the Run section above.
2. Open this repository as a workspace in VS Code. The included `.vscode/mcp.json` starts the MCP server with `python -m app.mcp_server`.
3. If you use Windows, change `command` to `${workspaceFolder}\\.venv\\Scripts\\python.exe`.
4. Enable the `playcrate-crm` server in the editor's MCP controls. Its tools can then read and change the CRM directly.

The MCP tools include `list_clients`/`get_client`/`create_client`/`update_client`/`delete_client`, corresponding deal, order, and product tools, plus `get_dashboard` and `get_pipeline`. Deal updates can move records through the pipeline; order updates can change fulfillment status. Client deletion is rejected when deals or orders still reference that client.

## Deploy to Prefect Horizon

The root `fastmcp.json` declares the Horizon entrypoint (`app/mcp_server.py:mcp`), Python version, and dependency file. Push the repository to GitHub, connect it from [Prefect Horizon](https://horizon.prefect.io), select this repository, and use `app/mcp_server.py:mcp` as the server entrypoint. Horizon will build and host the server at its remote MCP URL.

The CRM defaults to a SQLite database in the operating system's temporary directory so it can write in deployments where the application directory is read-only. Temporary storage is not durable; before relying on cloud edits, configure a persistent writable database or storage volume and set `TOY_CRM_DATABASE` to its mounted database file.

## API

- `GET /api/dashboard` — booked sales, client heat, pipeline totals, hot leads, recent orders, and low-stock alert.
- `GET /api/pipeline?temperature=hot|warm|cold` — filter open deals by lead heat.
- `GET/POST /api/clients`, `GET/PATCH/DELETE /api/clients/{id}` — manage shops and buyers.
- `GET/POST /api/deals`, `GET/PATCH/DELETE /api/deals/{id}` — manage quotes, stages, values, and lead heat.
- `GET/POST /api/sales`, `GET/PATCH/DELETE /api/sales/{id}` — manage orders and order status.
- `GET/POST /api/products`, `GET/PATCH/DELETE /api/products/{id}` — manage toy catalog and stock.

Deal stages are `lead` (Inquiry), `qualified`, `proposal` (Quote sent), `negotiation`, `won`, and `lost`. Lead heat is `hot`, `warm`, or `cold`; sample toy products include wooden toys, plush, STEM kits, puzzles, vehicles, and outdoor play. Amounts are represented in USD.

This starter app is intended for local development and does not include user authentication or production deployment hardening.
