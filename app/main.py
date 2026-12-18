import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


DATABASE_PATH = Path(
    os.environ.get(
        "TOY_CRM_DATABASE",
        Path(tempfile.gettempdir()) / "playcrate-crm" / "toy_crm.db",
    )
)
STATIC_PATH = Path(__file__).resolve().parent / "static"

Heat = Literal["hot", "warm", "cold"]
Stage = Literal["lead", "qualified", "proposal", "negotiation", "won", "lost"]
OrderStatus = Literal["pending", "packed", "delivered", "shipped", "cancelled"]

app = FastAPI(
    title="Playcrate CRM",
    description="A wholesale toy shop CRM for clients, deals, orders, and product inventory.",
    version="1.1.0",
)
app.mount("/static", StaticFiles(directory=STATIC_PATH), name="static")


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


def _add_column(connection: sqlite3.Connection, table: str, column: str, definition: str):
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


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
                client_type TEXT NOT NULL DEFAULT 'toy_shop',
                city TEXT,
                heat TEXT NOT NULL DEFAULT 'warm',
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
                order_number TEXT UNIQUE,
                order_status TEXT NOT NULL DEFAULT 'delivered',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL,
                age_range TEXT NOT NULL,
                price REAL NOT NULL CHECK(price >= 0),
                stock INTEGER NOT NULL CHECK(stock >= 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        _add_column(connection, "clients", "city", "TEXT")
        _add_column(connection, "clients", "heat", "TEXT NOT NULL DEFAULT 'warm'")
        _add_column(connection, "sales", "order_number", "TEXT")
        _add_column(connection, "sales", "order_status", "TEXT NOT NULL DEFAULT 'delivered'")
        connection.execute(
            """UPDATE sales SET order_number = 'PC-' || (1040 + id)
               WHERE order_number IS NULL"""
        )

        if connection.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 0:
            _seed_database(connection)


def _seed_database(connection: sqlite3.Connection):
    clients = [
        ("Luis Ortega", "luis@blockandbanner.example", "555-0101", "Block & Banner", "online", "Denver", "cold"),
        ("Sam Okonkwo", "sam@grandmasattic.example", "555-0102", "Grandma's Attic Gifts", "boutique", "Portland", "cold"),
        ("Devon Park", "devon@kidzoneretail.example", "555-0103", "KidZone Retail", "toy_shop", "Chicago", "warm"),
        ("Nina Alvarez", "nina@littlelantern.example", "555-0104", "Little Lantern Learning", "daycare", "Boston", "warm"),
        ("Ava Brooks", "ava@marblestreet.example", "555-0105", "Marble Street Toys", "boutique", "San Francisco", "warm"),
        ("Helen Cho", "helen@northwind.example", "555-0106", "Northwind Department Store", "department_store", "Minneapolis", "hot"),
        ("Riley Chen", "riley@playyard.example", "555-0107", "Play Yard Outdoors", "toy_shop", "San Diego", "hot"),
        ("Priya Shah", "priya@sunnysteps.example", "555-0108", "Sunny Steps Daycare", "daycare", "Seattle", "hot"),
        ("Tess Morgan", "tess@tinytots.example", "555-0109", "Tiny Tots Boutique", "boutique", "Austin", "hot"),
    ]
    connection.executemany(
        """INSERT INTO clients (name, email, phone, company, client_type, city, heat)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        clients,
    )
    products = [
        ("OD-BUB", "Bubble Cannon XL", "Hand crank, no batteries, refill bottle included.", "outdoor", "3-5", 22, 260),
        ("WD-BLK", "Cedar Block Town", "Forty-two blocks, painted roofs, fits a standard shelf.", "wooden", "3-5", 36, 240),
        ("ST-CIRC", "Circuit City Junior", "Snap circuits that light a cardboard city block.", "stem", "6-8", 58, 90),
        ("ST-GEAR", "Gear Garden Kit", "Classroom kit: gears, axles, and a teacher card.", "stem", "6-8", 46, 110),
        ("GM-MZE", "Lantern Maze Puzzle", "Sliding maze, ten minutes, no screen.", "games", "9-12", 19, 200),
        ("WD-TRN", "Maple Freight Train", "Eight-piece freight train with magnetic couplers.", "wooden", "3-5", 42, 180),
        ("PL-DINO", "Moss the Brontosaurus", "Recycled-fill plush, embroidered eyes, machine washable.", "plush", "0-2", 24, 320),
        ("PL-PNDA", "Pocket Pal Panda", "Counter plush sized for gift-with-purchase baskets.", "plush", "0-2", 14, 500),
        ("VH-RMP", "Rally Ramp Set", "Two cars and a fold-flat ramp for shop endcaps.", "vehicles", "3-5", 31, 150),
        ("DL-HSE", "Willow Dollhouse", "Three-room wooden dollhouse with a garden set.", "wooden", "3-5", 89, 40),
    ]
    connection.executemany(
        """INSERT INTO products (sku, name, description, category, age_range, price, stock)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        products,
    )
    deals = [
        (3, "Race car promo", "vehicles", 2200, "lost", "cold", "2026-11-01"),
        (4, "Infant soft-toy refill", "plush", 2800, "won", "hot", "2026-11-20"),
        (6, "Holiday toy endcap", "mixed toys", 15000, "proposal", "hot", "2026-12-06"),
        (8, "Classroom STEM kits", "stem", 7400, "negotiation", "hot", "2026-12-08"),
        (9, "Holiday plush wall", "plush", 4800, "negotiation", "hot", "2026-12-12"),
        (7, "Bubble cannon feature", "outdoor", 4300, "negotiation", "hot", "2026-12-14"),
        (3, "Q1 wooden core", "wooden", 9200, "proposal", "warm", "2026-12-18"),
        (9, "Valentine pocket pals", "plush", 1600, "qualified", "warm", "2027-01-15"),
        (7, "Summer bubble prebook", "outdoor", 6100, "qualified", "warm", "2027-01-20"),
        (1, "Relaunch assortment", "mixed toys", 3500, "lead", "cold", "2027-02-01"),
        (2, "Counter gift toys", "gifts", 900, "lead", "cold", "2027-03-01"),
    ]
    connection.executemany(
        """INSERT INTO deals
           (client_id, name, product_category, value, stage, lead_temperature, expected_close_date)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        deals,
    )
    orders = [
        (8, "PC-1044", "Circuit City Junior + Gear Garden Kit", 416, 8, "2026-12-01", "pending", "ST-CIRC x 4, ST-GEAR x 4"),
        (9, "PC-1043", "Moss the Brontosaurus + Pocket Pal Panda", 624, 36, "2026-11-28", "packed", "PL-DINO x 12, PL-PNDA x 24"),
        (4, "PC-1042", "Moss the Brontosaurus + Pocket Pal Panda", 1984, 116, "2026-11-20", "delivered", "PL-DINO x 36, PL-PNDA x 80"),
        (6, "PC-1041", "Maple Freight Train + Cedar Block Town", 1416, 36, "2026-11-12", "shipped", "WD-TRN x 20, WD-BLK x 16"),
        (1, "PC-1046", "Lantern Maze Puzzle + Rally Ramp Set", 376, 16, "2026-11-08", "cancelled", "GM-MZE x 10, VH-RMP x 6"),
        (7, "PC-1045", "Bubble Cannon XL", 396, 18, "2026-10-30", "delivered", "OD-BUB x 18"),
    ]
    connection.executemany(
        """INSERT INTO sales
           (client_id, order_number, product, amount, quantity, sold_on, order_status, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        orders,
    )


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone: str | None = None
    company: str | None = None
    client_type: str = "toy_shop"
    city: str | None = None
    heat: Heat = "warm"
    notes: str | None = None


class ClientPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, min_length=3, max_length=254)
    phone: str | None = None
    company: str | None = None
    client_type: str | None = None
    city: str | None = None
    heat: Heat | None = None
    notes: str | None = None


class DealCreate(BaseModel):
    client_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=160)
    product_category: str = Field(min_length=1, max_length=100)
    value: float = Field(ge=0)
    stage: Stage = "lead"
    lead_temperature: Heat = "warm"
    expected_close_date: date | None = None
    notes: str | None = None


class DealPatch(BaseModel):
    client_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    product_category: str | None = None
    value: float | None = Field(default=None, ge=0)
    stage: Stage | None = None
    lead_temperature: Heat | None = None
    expected_close_date: date | None = None
    notes: str | None = None


class SaleCreate(BaseModel):
    client_id: int = Field(gt=0)
    amount: float = Field(ge=0)
    product: str = Field(min_length=1, max_length=200)
    quantity: int = Field(gt=0)
    sold_on: date = Field(default_factory=date.today)
    order_status: OrderStatus = "pending"
    notes: str | None = None


class SalePatch(BaseModel):
    client_id: int | None = Field(default=None, gt=0)
    amount: float | None = Field(default=None, ge=0)
    product: str | None = None
    quantity: int | None = Field(default=None, gt=0)
    sold_on: date | None = None
    order_status: OrderStatus | None = None
    notes: str | None = None


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    category: str = Field(min_length=1, max_length=60)
    age_range: str = Field(min_length=1, max_length=20)
    price: float = Field(ge=0)
    stock: int = Field(ge=0)


class ProductPatch(BaseModel):
    sku: str | None = None
    name: str | None = None
    description: str | None = None
    category: str | None = None
    age_range: str | None = None
    price: float | None = Field(default=None, ge=0)
    stock: int | None = Field(default=None, ge=0)


def row_dict(row: sqlite3.Row) -> dict:
    return dict(row)


def _get_or_404(connection: sqlite3.Connection, table: str, record_id: int):
    row = connection.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"{table[:-1].title()} not found")
    return row


def _patch_record(connection, table: str, record_id: int, data: dict):
    updates = {key: value for key, value in data.items() if value is not None}
    if updates:
        columns = ", ".join(f"{key} = ?" for key in updates)
        cursor = connection.execute(
            f"UPDATE {table} SET {columns} WHERE id = ?",
            (*updates.values(), record_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"{table[:-1].title()} not found")
    return row_dict(_get_or_404(connection, table, record_id))


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_PATH / "index.html")


@app.get("/api/clients")
@app.get("/clients", include_in_schema=False)
def list_clients(search: str | None = None, heat: Heat | None = None):
    clauses, values = [], []
    if search:
        clauses.append("(name LIKE ? OR company LIKE ? OR city LIKE ? OR email LIKE ?)")
        term = f"%{search}%"
        values.extend([term] * 4)
    if heat:
        clauses.append("heat = ?")
        values.append(heat)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with database() as connection:
        rows = connection.execute(
            f"SELECT * FROM clients {where} ORDER BY company, name", values
        ).fetchall()
        return [row_dict(row) for row in rows]


@app.post("/api/clients", status_code=status.HTTP_201_CREATED)
@app.post("/clients", status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_client(client: ClientCreate):
    data = client.model_dump()
    columns = ", ".join(data)
    placeholders = ", ".join("?" for _ in data)
    try:
        with database() as connection:
            cursor = connection.execute(
                f"INSERT INTO clients ({columns}) VALUES ({placeholders})", tuple(data.values())
            )
            return row_dict(_get_or_404(connection, "clients", cursor.lastrowid))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="A client with this email already exists") from exc


@app.get("/api/clients/{client_id}")
@app.get("/clients/{client_id}", include_in_schema=False)
def get_client(client_id: int):
    with database() as connection:
        return row_dict(_get_or_404(connection, "clients", client_id))


@app.patch("/api/clients/{client_id}")
@app.patch("/clients/{client_id}", include_in_schema=False)
def patch_client(client_id: int, client: ClientPatch):
    try:
        with database() as connection:
            return _patch_record(connection, "clients", client_id, client.model_dump(exclude_unset=True))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="A client with this email already exists") from exc


@app.put("/api/clients/{client_id}", include_in_schema=False)
@app.put("/clients/{client_id}", include_in_schema=False)
def replace_client(client_id: int, client: ClientCreate):
    return patch_client(client_id, ClientPatch(**client.model_dump()))


@app.delete("/api/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
@app.delete("/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
def delete_client(client_id: int):
    with database() as connection:
        try:
            cursor = connection.execute("DELETE FROM clients WHERE id = ?", (client_id,))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Client has deals or sales and cannot be deleted") from exc
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Client not found")


@app.get("/api/deals")
@app.get("/deals", include_in_schema=False)
def list_deals(
    stage: Stage | None = None,
    temperature: Heat | None = None,
    lead_temperature: Heat | None = None,
    client_id: int | None = Query(default=None, gt=0),
):
    clauses, values = [], []
    if stage:
        clauses.append("stage = ?")
        values.append(stage)
    heat = temperature or lead_temperature
    if heat:
        clauses.append("lead_temperature = ?")
        values.append(heat)
    if client_id:
        clauses.append("client_id = ?")
        values.append(client_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with database() as connection:
        rows = connection.execute(
            f"""SELECT deals.*, clients.company AS client_name, clients.city AS client_city
                FROM deals JOIN clients ON clients.id = deals.client_id
                {where} ORDER BY deals.created_at DESC, deals.id DESC""",
            values,
        ).fetchall()
        return [row_dict(row) for row in rows]


@app.post("/api/deals", status_code=status.HTTP_201_CREATED)
@app.post("/deals", status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_deal(deal: DealCreate):
    data = deal.model_dump()
    data["expected_close_date"] = data["expected_close_date"].isoformat() if data["expected_close_date"] else None
    with database() as connection:
        if connection.execute("SELECT 1 FROM clients WHERE id = ?", (deal.client_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Client not found")
        columns = ", ".join(data)
        placeholders = ", ".join("?" for _ in data)
        cursor = connection.execute(
            f"INSERT INTO deals ({columns}) VALUES ({placeholders})", tuple(data.values())
        )
        return row_dict(_get_or_404(connection, "deals", cursor.lastrowid))


@app.get("/api/deals/{deal_id}")
@app.get("/deals/{deal_id}", include_in_schema=False)
def get_deal(deal_id: int):
    with database() as connection:
        return row_dict(_get_or_404(connection, "deals", deal_id))


@app.patch("/api/deals/{deal_id}")
@app.patch("/deals/{deal_id}", include_in_schema=False)
def patch_deal(deal_id: int, deal: DealPatch):
    data = deal.model_dump(exclude_unset=True)
    if data.get("expected_close_date") is not None:
        data["expected_close_date"] = data["expected_close_date"].isoformat()
    with database() as connection:
        if data.get("client_id") is not None and connection.execute(
            "SELECT 1 FROM clients WHERE id = ?", (data["client_id"],)
        ).fetchone() is None:
            raise HTTPException(status_code=404, detail="Client not found")
        return _patch_record(connection, "deals", deal_id, data)


@app.put("/api/deals/{deal_id}", include_in_schema=False)
@app.put("/deals/{deal_id}", include_in_schema=False)
def replace_deal(deal_id: int, deal: DealCreate):
    return patch_deal(deal_id, DealPatch(**deal.model_dump()))


@app.delete("/api/deals/{deal_id}", status_code=status.HTTP_204_NO_CONTENT)
@app.delete("/deals/{deal_id}", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
def delete_deal(deal_id: int):
    with database() as connection:
        cursor = connection.execute("DELETE FROM deals WHERE id = ?", (deal_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Deal not found")


@app.get("/api/sales")
@app.get("/sales", include_in_schema=False)
def list_sales(client_id: int | None = Query(default=None, gt=0)):
    with database() as connection:
        clauses, values = [], []
        if client_id:
            clauses.append("sales.client_id = ?")
            values.append(client_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = connection.execute(
            f"""SELECT sales.*, clients.company AS client_name
                FROM sales JOIN clients ON clients.id = sales.client_id
                {where} ORDER BY sales.sold_on DESC, sales.id DESC""",
            values,
        ).fetchall()
        return [row_dict(row) for row in rows]


@app.post("/api/sales", status_code=status.HTTP_201_CREATED)
@app.post("/sales", status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_sale(sale: SaleCreate):
    data = sale.model_dump()
    data["sold_on"] = data["sold_on"].isoformat()
    with database() as connection:
        if connection.execute("SELECT 1 FROM clients WHERE id = ?", (sale.client_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Client not found")
        cursor = connection.execute(
            """INSERT INTO sales (client_id, amount, product, quantity, sold_on, order_status, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                data["client_id"], data["amount"], data["product"], data["quantity"],
                data["sold_on"], data["order_status"], data["notes"],
            ),
        )
        order_number = f"PC-{1040 + cursor.lastrowid}"
        connection.execute("UPDATE sales SET order_number = ? WHERE id = ?", (order_number, cursor.lastrowid))
        return row_dict(_get_or_404(connection, "sales", cursor.lastrowid))


@app.get("/api/sales/{sale_id}")
@app.get("/sales/{sale_id}", include_in_schema=False)
def get_sale(sale_id: int):
    with database() as connection:
        return row_dict(_get_or_404(connection, "sales", sale_id))


@app.patch("/api/sales/{sale_id}")
@app.patch("/sales/{sale_id}", include_in_schema=False)
def patch_sale(sale_id: int, sale: SalePatch):
    data = sale.model_dump(exclude_unset=True)
    if data.get("sold_on") is not None:
        data["sold_on"] = data["sold_on"].isoformat()
    with database() as connection:
        if data.get("client_id") is not None and connection.execute(
            "SELECT 1 FROM clients WHERE id = ?", (data["client_id"],)
        ).fetchone() is None:
            raise HTTPException(status_code=404, detail="Client not found")
        return _patch_record(connection, "sales", sale_id, data)


@app.delete("/api/sales/{sale_id}", status_code=status.HTTP_204_NO_CONTENT)
@app.delete("/sales/{sale_id}", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
def delete_sale(sale_id: int):
    with database() as connection:
        cursor = connection.execute("DELETE FROM sales WHERE id = ?", (sale_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Sale not found")


@app.get("/api/products")
def list_products(search: str | None = None, category: str | None = None):
    clauses, values = [], []
    if search:
        clauses.append("(name LIKE ? OR sku LIKE ? OR description LIKE ?)")
        term = f"%{search}%"
        values.extend([term] * 3)
    if category:
        clauses.append("category = ?")
        values.append(category)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with database() as connection:
        rows = connection.execute(
            f"SELECT * FROM products {where} ORDER BY category, name", values
        ).fetchall()
        return [row_dict(row) for row in rows]


@app.post("/api/products", status_code=status.HTTP_201_CREATED)
def create_product(product: ProductCreate):
    data = product.model_dump()
    columns = ", ".join(data)
    placeholders = ", ".join("?" for _ in data)
    try:
        with database() as connection:
            cursor = connection.execute(
                f"INSERT INTO products ({columns}) VALUES ({placeholders})", tuple(data.values())
            )
            return row_dict(_get_or_404(connection, "products", cursor.lastrowid))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="A product with this SKU already exists") from exc


@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    with database() as connection:
        return row_dict(_get_or_404(connection, "products", product_id))


@app.patch("/api/products/{product_id}")
def patch_product(product_id: int, product: ProductPatch):
    try:
        with database() as connection:
            return _patch_record(connection, "products", product_id, product.model_dump(exclude_unset=True))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="A product with this SKU already exists") from exc


@app.delete("/api/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int):
    with database() as connection:
        cursor = connection.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Product not found")


@app.get("/api/pipeline")
@app.get("/pipeline", include_in_schema=False)
def get_pipeline(
    temperature: Heat | None = None,
    lead_temperature: Heat | None = None,
):
    heat = temperature or lead_temperature
    with database() as connection:
        clauses = ["stage NOT IN ('won', 'lost')"]
        values = []
        if heat:
            clauses.append("lead_temperature = ?")
            values.append(heat)
        where = " AND ".join(clauses)
        deals = connection.execute(
            f"""SELECT deals.*, clients.company AS client_name, clients.city AS client_city
                FROM deals JOIN clients ON clients.id = deals.client_id
                WHERE {where} ORDER BY deals.expected_close_date, deals.id""",
            values,
        ).fetchall()
        stages = connection.execute(
            """SELECT stage, COUNT(*) AS deal_count, SUM(value) AS total_value
               FROM deals WHERE stage NOT IN ('won', 'lost') GROUP BY stage"""
        ).fetchall()
        temperatures = connection.execute(
            """SELECT lead_temperature, COUNT(*) AS deal_count, SUM(value) AS total_value
               FROM deals WHERE stage NOT IN ('won', 'lost') GROUP BY lead_temperature"""
        ).fetchall()
        all_stages = list(stages)
        return {
            "open_deal_count": sum(row["deal_count"] for row in all_stages),
            "open_pipeline_value": sum(row["total_value"] or 0 for row in all_stages),
            "deals": [row_dict(row) for row in deals],
            "by_stage": [row_dict(row) for row in stages],
            "by_lead_temperature": [row_dict(row) for row in temperatures],
        }


@app.get("/api/dashboard")
@app.get("/dashboard", include_in_schema=False)
def get_dashboard():
    with database() as connection:
        totals = row_dict(
            connection.execute(
                """SELECT
                     (SELECT COUNT(*) FROM clients) AS client_count,
                     (SELECT COUNT(*) FROM deals WHERE stage NOT IN ('won', 'lost')) AS open_deal_count,
                     (SELECT COALESCE(SUM(value), 0) FROM deals WHERE stage NOT IN ('won', 'lost')) AS pipeline_value,
                     (SELECT COUNT(*) FROM deals WHERE stage NOT IN ('won', 'lost') AND lead_temperature = 'hot') AS hot_lead_count,
                     (SELECT COALESCE(SUM(value), 0) FROM deals WHERE stage NOT IN ('won', 'lost') AND lead_temperature = 'hot') AS hot_lead_value,
                     (SELECT COALESCE(SUM(amount), 0) FROM sales WHERE order_status != 'cancelled') AS sales_revenue,
                     (SELECT COUNT(*) FROM sales WHERE order_status != 'cancelled') AS active_order_count,
                     (SELECT COUNT(*) FROM sales WHERE order_status IN ('pending', 'packed', 'shipped')) AS moving_order_count,
                     (SELECT COUNT(*) FROM clients WHERE heat = 'hot') AS hot_client_count,
                     (SELECT COUNT(*) FROM clients WHERE heat = 'warm') AS warm_client_count,
                     (SELECT COUNT(*) FROM clients WHERE heat = 'cold') AS cold_client_count"""
            ).fetchone()
        )
        hot_leads = connection.execute(
            """SELECT deals.*, clients.company AS client_name
               FROM deals JOIN clients ON clients.id = deals.client_id
               WHERE deals.stage NOT IN ('won', 'lost') AND deals.lead_temperature = 'hot'
               ORDER BY deals.expected_close_date LIMIT 6"""
        ).fetchall()
        recent_orders = connection.execute(
            """SELECT sales.*, clients.company AS client_name
               FROM sales JOIN clients ON clients.id = sales.client_id
               ORDER BY sales.sold_on DESC, sales.id DESC LIMIT 5"""
        ).fetchall()
        low_stock = connection.execute(
            "SELECT * FROM products WHERE stock <= 50 ORDER BY stock, name LIMIT 1"
        ).fetchone()
        return {
            **totals,
            "hot_leads": [row_dict(row) for row in hot_leads],
            "recent_orders": [row_dict(row) for row in recent_orders],
            "low_stock_product": row_dict(low_stock) if low_stock else None,
        }


initialize_database()
