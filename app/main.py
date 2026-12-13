import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field


DATABASE_PATH = Path(
    os.environ.get("TOY_CRM_DATABASE", Path(__file__).resolve().parent.parent / "toy_crm.db")
)

LeadTemperature = Literal["hot", "warm", "cold"]
DealStage = Literal["lead", "qualified", "proposal", "negotiation", "won", "lost"]

app = FastAPI(
    title="Toy Shop CRM",
    description="A lightweight CRM API for toy retailers, wholesale buyers, and sales teams.",
    version="1.0.0",
)


@contextmanager
def database():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with database() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT,
                company TEXT,
                client_type TEXT NOT NULL DEFAULT 'retail_store',
                notes TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
                name TEXT NOT NULL,
                product_category TEXT NOT NULL,
                value REAL NOT NULL CHECK(value >= 0),
                stage TEXT NOT NULL DEFAULT 'lead',
                lead_temperature TEXT NOT NULL DEFAULT 'warm',
                expected_close_date TEXT,
                notes TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
                deal_id INTEGER REFERENCES deals(id) ON DELETE SET NULL,
                amount REAL NOT NULL CHECK(amount >= 0),
                product TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                sold_on TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        client_count = connection.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
        if client_count == 0:
            connection.executemany(
                """INSERT INTO clients (name, email, phone, company, client_type, notes)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    ("Maya Chen", "maya@littleacorn.example", "555-0101", "Little Acorn Toys", "retail_store", "Interested in sustainable wooden toys."),
                    ("Jordan Patel", "jordan@playplanet.example", "555-0102", "Play Planet", "retail_chain", "Planning a summer outdoor-play promotion."),
                    ("Alex Rivera", "alex@brightstar.example", "555-0103", "Bright Star Daycare", "daycare", "Asked about a classroom starter bundle."),
                ],
            )
            connection.executemany(
                """INSERT INTO deals
                   (client_id, name, product_category, value, stage, lead_temperature, expected_close_date, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (1, "Woodland Wonders restock", "wooden toys", 2400.00, "proposal", "hot", "2026-07-15", "Quote sent for stacking toys and puzzles."),
                    (2, "Summer outdoor play display", "outdoor toys", 7800.00, "qualified", "warm", "2026-08-01", "Discussing bulk pricing for three stores."),
                    (3, "Daycare discovery bundle", "educational toys", 950.00, "lead", "cold", "2026-09-10", "Follow up after their next budget review."),
                ],
            )
            connection.execute(
                """INSERT INTO sales (client_id, deal_id, amount, product, quantity, sold_on, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (1, None, 360.00, "Wooden rainbow stacker", 12, "2026-06-01", "Opening order"),
            )


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone: str | None = None
    company: str | None = None
    client_type: Literal["retail_store", "retail_chain", "daycare", "distributor", "individual"] = "retail_store"
    notes: str | None = None


class ClientUpdate(ClientCreate):
    pass


class DealCreate(BaseModel):
    client_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=160)
    product_category: str = Field(min_length=1, max_length=100)
    value: float = Field(ge=0)
    stage: DealStage = "lead"
    lead_temperature: LeadTemperature = "warm"
    expected_close_date: date | None = None
    notes: str | None = None


class DealUpdate(DealCreate):
    pass


class SaleCreate(BaseModel):
    client_id: int = Field(gt=0)
    deal_id: int | None = Field(default=None, gt=0)
    amount: float = Field(ge=0)
    product: str = Field(min_length=1, max_length=160)
    quantity: int = Field(gt=0)
    sold_on: date = Field(default_factory=date.today)
    notes: str | None = None


class Client(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str | None
    company: str | None
    client_type: str
    notes: str | None
    created_at: str


class Deal(BaseModel):
    id: int
    client_id: int
    name: str
    product_category: str
    value: float
    stage: DealStage
    lead_temperature: LeadTemperature
    expected_close_date: date | None
    notes: str | None
    created_at: str


class Sale(BaseModel):
    id: int
    client_id: int
    deal_id: int | None
    amount: float
    product: str
    quantity: int
    sold_on: date
    notes: str | None
    created_at: str


def row_dict(row: sqlite3.Row) -> dict:
    return dict(row)


def ensure_client(connection: sqlite3.Connection, client_id: int):
    if connection.execute("SELECT 1 FROM clients WHERE id = ?", (client_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Client not found")


@app.get("/", tags=["general"])
def home():
    return {"message": "Welcome to Toy Shop CRM", "docs": "/docs", "database": str(DATABASE_PATH)}


@app.get("/clients", response_model=list[Client], tags=["clients"])
def list_clients(search: str | None = Query(default=None, description="Match client name, company, or email")):
    with database() as connection:
        if search:
            term = f"%{search}%"
            rows = connection.execute(
                """SELECT * FROM clients WHERE name LIKE ? OR company LIKE ? OR email LIKE ?
                   ORDER BY name""",
                (term, term, term),
            ).fetchall()
        else:
            rows = connection.execute("SELECT * FROM clients ORDER BY name").fetchall()
        return [row_dict(row) for row in rows]


@app.post("/clients", response_model=Client, status_code=status.HTTP_201_CREATED, tags=["clients"])
def create_client(client: ClientCreate):
    try:
        with database() as connection:
            cursor = connection.execute(
                """INSERT INTO clients (name, email, phone, company, client_type, notes)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                tuple(client.model_dump().values()),
            )
            row = connection.execute("SELECT * FROM clients WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return row_dict(row)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="A client with this email already exists") from exc


@app.get("/clients/{client_id}", response_model=Client, tags=["clients"])
def get_client(client_id: int):
    with database() as connection:
        row = connection.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Client not found")
        return row_dict(row)


@app.put("/clients/{client_id}", response_model=Client, tags=["clients"])
def update_client(client_id: int, client: ClientUpdate):
    try:
        with database() as connection:
            cursor = connection.execute(
                """UPDATE clients SET name=?, email=?, phone=?, company=?, client_type=?, notes=?
                   WHERE id=?""",
                (*client.model_dump().values(), client_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Client not found")
            return row_dict(connection.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone())
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="A client with this email already exists") from exc


@app.delete("/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["clients"])
def delete_client(client_id: int):
    with database() as connection:
        try:
            cursor = connection.execute("DELETE FROM clients WHERE id = ?", (client_id,))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Client has deals or sales and cannot be deleted") from exc
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Client not found")


@app.get("/deals", response_model=list[Deal], tags=["deals"])
def list_deals(
    stage: DealStage | None = None,
    lead_temperature: LeadTemperature | None = None,
    client_id: int | None = Query(default=None, gt=0),
):
    clauses, values = [], []
    if stage:
        clauses.append("stage = ?")
        values.append(stage)
    if lead_temperature:
        clauses.append("lead_temperature = ?")
        values.append(lead_temperature)
    if client_id:
        clauses.append("client_id = ?")
        values.append(client_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with database() as connection:
        rows = connection.execute(f"SELECT * FROM deals {where} ORDER BY created_at DESC, id DESC", values).fetchall()
        return [row_dict(row) for row in rows]


@app.post("/deals", response_model=Deal, status_code=status.HTTP_201_CREATED, tags=["deals"])
def create_deal(deal: DealCreate):
    data = deal.model_dump()
    data["expected_close_date"] = data["expected_close_date"].isoformat() if data["expected_close_date"] else None
    with database() as connection:
        ensure_client(connection, deal.client_id)
        cursor = connection.execute(
            """INSERT INTO deals
               (client_id, name, product_category, value, stage, lead_temperature, expected_close_date, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            tuple(data.values()),
        )
        return row_dict(connection.execute("SELECT * FROM deals WHERE id = ?", (cursor.lastrowid,)).fetchone())


@app.get("/deals/{deal_id}", response_model=Deal, tags=["deals"])
def get_deal(deal_id: int):
    with database() as connection:
        row = connection.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Deal not found")
        return row_dict(row)


@app.put("/deals/{deal_id}", response_model=Deal, tags=["deals"])
def update_deal(deal_id: int, deal: DealUpdate):
    data = deal.model_dump()
    data["expected_close_date"] = data["expected_close_date"].isoformat() if data["expected_close_date"] else None
    with database() as connection:
        ensure_client(connection, deal.client_id)
        cursor = connection.execute(
            """UPDATE deals SET client_id=?, name=?, product_category=?, value=?, stage=?,
               lead_temperature=?, expected_close_date=?, notes=? WHERE id=?""",
            (*data.values(), deal_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Deal not found")
        return row_dict(connection.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone())


@app.delete("/deals/{deal_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["deals"])
def delete_deal(deal_id: int):
    with database() as connection:
        cursor = connection.execute("DELETE FROM deals WHERE id = ?", (deal_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Deal not found")


@app.get("/sales", response_model=list[Sale], tags=["sales"])
def list_sales(client_id: int | None = Query(default=None, gt=0)):
    with database() as connection:
        if client_id:
            rows = connection.execute(
                "SELECT * FROM sales WHERE client_id = ? ORDER BY sold_on DESC, id DESC", (client_id,)
            ).fetchall()
        else:
            rows = connection.execute("SELECT * FROM sales ORDER BY sold_on DESC, id DESC").fetchall()
        return [row_dict(row) for row in rows]


@app.post("/sales", response_model=Sale, status_code=status.HTTP_201_CREATED, tags=["sales"])
def create_sale(sale: SaleCreate):
    data = sale.model_dump()
    data["sold_on"] = data["sold_on"].isoformat()
    with database() as connection:
        ensure_client(connection, sale.client_id)
        if sale.deal_id is not None and connection.execute(
            "SELECT 1 FROM deals WHERE id = ? AND client_id = ?", (sale.deal_id, sale.client_id)
        ).fetchone() is None:
            raise HTTPException(status_code=404, detail="Deal not found for this client")
        cursor = connection.execute(
            """INSERT INTO sales (client_id, deal_id, amount, product, quantity, sold_on, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            tuple(data.values()),
        )
        return row_dict(connection.execute("SELECT * FROM sales WHERE id = ?", (cursor.lastrowid,)).fetchone())


@app.get("/pipeline", tags=["pipeline"])
def get_pipeline():
    with database() as connection:
        stages = connection.execute(
            """SELECT stage, COUNT(*) AS deal_count, SUM(value) AS total_value
               FROM deals WHERE stage NOT IN ('won', 'lost') GROUP BY stage"""
        ).fetchall()
        temperatures = connection.execute(
            """SELECT lead_temperature, COUNT(*) AS deal_count, SUM(value) AS total_value
               FROM deals WHERE stage NOT IN ('won', 'lost') GROUP BY lead_temperature"""
        ).fetchall()
        return {
            "open_deal_count": sum(row["deal_count"] for row in stages),
            "open_pipeline_value": sum(row["total_value"] or 0 for row in stages),
            "by_stage": [row_dict(row) for row in stages],
            "by_lead_temperature": [row_dict(row) for row in temperatures],
        }


@app.get("/dashboard", tags=["general"])
def get_dashboard():
    with database() as connection:
        totals = connection.execute(
            """SELECT
                 (SELECT COUNT(*) FROM clients) AS client_count,
                 (SELECT COUNT(*) FROM deals WHERE stage NOT IN ('won', 'lost')) AS open_deal_count,
                 (SELECT COALESCE(SUM(value), 0) FROM deals WHERE stage NOT IN ('won', 'lost')) AS pipeline_value,
                 (SELECT COUNT(*) FROM sales) AS sale_count,
                 (SELECT COALESCE(SUM(amount), 0) FROM sales) AS sales_revenue"""
        ).fetchone()
        return row_dict(totals)


initialize_database()
