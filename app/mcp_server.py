import sys
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from fastmcp import FastMCP

REPOSITORY_ROOT = str(Path(__file__).resolve().parents[1])
if REPOSITORY_ROOT not in sys.path:
    sys.path.insert(0, REPOSITORY_ROOT)

from app.main import (
    ClientCreate,
    ClientPatch,
    DealCreate,
    DealPatch,
    ProductCreate,
    ProductPatch,
    SaleCreate,
    SalePatch,
    create_client as api_create_client,
    create_deal as api_create_deal,
    create_product as api_create_product,
    create_sale as api_create_sale,
    delete_client as api_delete_client,
    delete_deal as api_delete_deal,
    delete_product as api_delete_product,
    delete_sale as api_delete_sale,
    get_client as api_get_client,
    get_dashboard as api_get_dashboard,
    get_deal as api_get_deal,
    get_pipeline as api_get_pipeline,
    get_product as api_get_product,
    get_sale as api_get_sale,
    list_clients as api_list_clients,
    list_deals as api_list_deals,
    list_products as api_list_products,
    list_sales as api_list_sales,
    patch_client as api_patch_client,
    patch_deal as api_patch_deal,
    patch_product as api_patch_product,
    patch_sale as api_patch_sale,
)


mcp = FastMCP(
    "Playcrate CRM",
    instructions=(
        "Manage the Playcrate wholesale toy CRM. Use the client, deal, order, and product tools "
        "to read or change records. Deal heat is hot, warm, or cold; stages are lead, qualified, "
        "proposal, negotiation, won, or lost. Order statuses are pending, packed, shipped, "
        "delivered, or cancelled. Amounts are in USD."
    ),
)


def _call_api(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except HTTPException as exc:
        raise ValueError(f"{exc.status_code}: {exc.detail}") from exc


def _provided(**values):
    return {key: value for key, value in values.items() if value is not None}


@mcp.tool()
def get_dashboard() -> dict:
    """Read the Playcrate morning book: pipeline, hot leads, booked sales, client heat, and low stock."""
    return api_get_dashboard()


@mcp.tool()
def get_pipeline(temperature: Literal["hot", "warm", "cold"] | None = None) -> dict:
    """Read open deals, optionally filtered to hot, warm, or cold leads."""
    return api_get_pipeline(temperature=temperature)


@mcp.tool()
def list_clients(
    search: str | None = None,
    heat: Literal["hot", "warm", "cold"] | None = None,
) -> list[dict]:
    """List toy shops and buyers, optionally searching by name, shop, city, or email and filtering by heat."""
    return api_list_clients(search=search, heat=heat)


@mcp.tool()
def get_client(client_id: int) -> dict:
    """Get one client by ID."""
    return _call_api(api_get_client, client_id)


@mcp.tool()
def create_client(
    name: str,
    email: str,
    company: str | None = None,
    phone: str | None = None,
    client_type: str = "toy_shop",
    city: str | None = None,
    heat: Literal["hot", "warm", "cold"] = "warm",
    notes: str | None = None,
) -> dict:
    """Add a shop or buyer to the CRM."""
    client = ClientCreate(
        name=name,
        email=email,
        company=company,
        phone=phone,
        client_type=client_type,
        city=city,
        heat=heat,
        notes=notes,
    )
    return _call_api(api_create_client, client)


@mcp.tool()
def update_client(
    client_id: int,
    name: str | None = None,
    email: str | None = None,
    company: str | None = None,
    phone: str | None = None,
    client_type: str | None = None,
    city: str | None = None,
    heat: Literal["hot", "warm", "cold"] | None = None,
    notes: str | None = None,
) -> dict:
    """Edit a client's supplied fields without changing the others."""
    patch = ClientPatch(**_provided(
        name=name,
        email=email,
        company=company,
        phone=phone,
        client_type=client_type,
        city=city,
        heat=heat,
        notes=notes,
    ))
    return _call_api(api_patch_client, client_id, patch)


@mcp.tool()
def delete_client(client_id: int) -> dict:
    """Delete a client. Clients linked to deals or orders must be retained."""
    _call_api(api_delete_client, client_id)
    return {"deleted": True, "client_id": client_id}


@mcp.tool()
def list_deals(
    stage: Literal["lead", "qualified", "proposal", "negotiation", "won", "lost"] | None = None,
    temperature: Literal["hot", "warm", "cold"] | None = None,
    client_id: int | None = None,
) -> list[dict]:
    """List deals, optionally filtered by stage, lead heat, or client."""
    return api_list_deals(stage=stage, temperature=temperature, client_id=client_id)


@mcp.tool()
def get_deal(deal_id: int) -> dict:
    """Get one deal by ID."""
    return _call_api(api_get_deal, deal_id)


@mcp.tool()
def create_deal(
    client_id: int,
    name: str,
    product_category: str,
    value: float,
    stage: Literal["lead", "qualified", "proposal", "negotiation", "won", "lost"] = "lead",
    lead_temperature: Literal["hot", "warm", "cold"] = "warm",
    expected_close_date: str | None = None,
    notes: str | None = None,
) -> dict:
    """Create a sales deal; use an ISO date such as 2026-12-20 for its expected close."""
    deal = DealCreate(
        client_id=client_id,
        name=name,
        product_category=product_category,
        value=value,
        stage=stage,
        lead_temperature=lead_temperature,
        expected_close_date=expected_close_date,
        notes=notes,
    )
    return _call_api(api_create_deal, deal)


@mcp.tool()
def update_deal(
    deal_id: int,
    client_id: int | None = None,
    name: str | None = None,
    product_category: str | None = None,
    value: float | None = None,
    stage: Literal["lead", "qualified", "proposal", "negotiation", "won", "lost"] | None = None,
    lead_temperature: Literal["hot", "warm", "cold"] | None = None,
    expected_close_date: str | None = None,
    notes: str | None = None,
) -> dict:
    """Edit a deal's supplied fields, including moving it through the sales pipeline."""
    values = _provided(
        client_id=client_id,
        name=name,
        product_category=product_category,
        value=value,
        stage=stage,
        lead_temperature=lead_temperature,
        expected_close_date=expected_close_date,
        notes=notes,
    )
    return _call_api(api_patch_deal, deal_id, DealPatch(**values))


@mcp.tool()
def delete_deal(deal_id: int) -> dict:
    """Delete a deal by ID."""
    _call_api(api_delete_deal, deal_id)
    return {"deleted": True, "deal_id": deal_id}


@mcp.tool()
def list_orders(client_id: int | None = None) -> list[dict]:
    """List sales orders, optionally for one client."""
    return api_list_sales(client_id=client_id)


@mcp.tool()
def get_order(order_id: int) -> dict:
    """Get one order by ID."""
    return _call_api(api_get_sale, order_id)


@mcp.tool()
def create_order(
    client_id: int,
    product: str,
    amount: float,
    quantity: int,
    order_status: Literal["pending", "packed", "shipped", "delivered", "cancelled"] = "pending",
    sold_on: str | None = None,
    notes: str | None = None,
) -> dict:
    """Book a toy order for a client. Amount is the total in USD; sold_on accepts an ISO date."""
    values = {
        "client_id": client_id,
        "product": product,
        "amount": amount,
        "quantity": quantity,
        "order_status": order_status,
        "notes": notes,
    }
    if sold_on is not None:
        values["sold_on"] = sold_on
    return _call_api(api_create_sale, SaleCreate(**values))


@mcp.tool()
def update_order(
    order_id: int,
    client_id: int | None = None,
    product: str | None = None,
    amount: float | None = None,
    quantity: int | None = None,
    order_status: Literal["pending", "packed", "shipped", "delivered", "cancelled"] | None = None,
    sold_on: str | None = None,
    notes: str | None = None,
) -> dict:
    """Edit an order, including its fulfillment status."""
    patch = SalePatch(**_provided(
        client_id=client_id,
        product=product,
        amount=amount,
        quantity=quantity,
        order_status=order_status,
        sold_on=sold_on,
        notes=notes,
    ))
    return _call_api(api_patch_sale, order_id, patch)


@mcp.tool()
def delete_order(order_id: int) -> dict:
    """Delete an order by ID."""
    _call_api(api_delete_sale, order_id)
    return {"deleted": True, "order_id": order_id}


@mcp.tool()
def list_products(search: str | None = None, category: str | None = None) -> list[dict]:
    """List toys in the catalog, optionally searching by SKU/name or filtering by category."""
    return api_list_products(search=search, category=category)


@mcp.tool()
def get_product(product_id: int) -> dict:
    """Get one catalog toy by ID."""
    return _call_api(api_get_product, product_id)


@mcp.tool()
def create_product(
    sku: str,
    name: str,
    category: str,
    age_range: str,
    price: float,
    stock: int,
    description: str = "",
) -> dict:
    """Add a toy to the catalog."""
    product = ProductCreate(
        sku=sku,
        name=name,
        category=category,
        age_range=age_range,
        price=price,
        stock=stock,
        description=description,
    )
    return _call_api(api_create_product, product)


@mcp.tool()
def update_product(
    product_id: int,
    sku: str | None = None,
    name: str | None = None,
    category: str | None = None,
    age_range: str | None = None,
    price: float | None = None,
    stock: int | None = None,
    description: str | None = None,
) -> dict:
    """Edit a catalog toy's supplied fields, including its price or available stock."""
    patch = ProductPatch(**_provided(
        sku=sku,
        name=name,
        category=category,
        age_range=age_range,
        price=price,
        stock=stock,
        description=description,
    ))
    return _call_api(api_patch_product, product_id, patch)


@mcp.tool()
def delete_product(product_id: int) -> dict:
    """Delete a toy from the catalog."""
    _call_api(api_delete_product, product_id)
    return {"deleted": True, "product_id": product_id}


if __name__ == "__main__":
    mcp.run(transport="stdio")
