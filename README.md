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

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the CRM, or [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for interactive API documentation. The app creates `toy_crm.db` and loads sample shops, toys, deals, and orders when starting with an empty database. Set `TOY_CRM_DATABASE` to use a different SQLite file.

## API

- `GET /api/dashboard` — booked sales, client heat, pipeline totals, hot leads, recent orders, and low-stock alert.
- `GET /api/pipeline?temperature=hot|warm|cold` — filter open deals by lead heat.
- `GET/POST /api/clients`, `GET/PATCH/DELETE /api/clients/{id}` — manage shops and buyers.
- `GET/POST /api/deals`, `GET/PATCH/DELETE /api/deals/{id}` — manage quotes, stages, values, and lead heat.
- `GET/POST /api/sales`, `GET/PATCH/DELETE /api/sales/{id}` — manage orders and order status.
- `GET/POST /api/products`, `GET/PATCH/DELETE /api/products/{id}` — manage toy catalog and stock.

Deal stages are `lead` (Inquiry), `qualified`, `proposal` (Quote sent), `negotiation`, `won`, and `lost`. Lead heat is `hot`, `warm`, or `cold`; sample toy products include wooden toys, plush, STEM kits, puzzles, vehicles, and outdoor play. Amounts are represented in USD.

This starter app is intended for local development and does not include user authentication or production deployment hardening.
