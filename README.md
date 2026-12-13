# Toy Shop CRM

A small, local CRM API for a toy retailer. It tracks retail clients, toy-product deals, hot/warm/cold leads, sales, and pipeline totals in a persistent SQLite database.

## Run it

```bash
cd playcrate-crm
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the interactive API explorer. On first run, the app creates `toy_crm.db` and adds sample toy-store clients, deals, and a sale. Set `TOY_CRM_DATABASE` to use a different SQLite file.

## API

- `GET/POST /clients`, `GET/PUT/DELETE /clients/{client_id}` — manage toy-store clients; `GET /clients?search=acorn` searches names, companies, and emails.
- `GET/POST /deals`, `GET/PUT/DELETE /deals/{deal_id}` — manage deals; filter with `stage`, `lead_temperature`, and `client_id`.
- `GET/POST /sales` — view and record completed sales.
- `GET /pipeline` — open pipeline totals grouped by deal stage and hot/warm/cold lead temperature.
- `GET /dashboard` — client, open-deal, pipeline, and sales totals.

Deal stages are `lead`, `qualified`, `proposal`, `negotiation`, `won`, and `lost`. Client types include retail stores, chains, daycares, distributors, and individuals. Amounts are represented in the shop's chosen currency; add a currency setting before using this for multi-currency reporting.

This starter app is intended for local development and does not include user authentication or production deployment hardening.
