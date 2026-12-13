import os
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
temp_db.close()
os.environ["TOY_CRM_DATABASE"] = temp_db.name

from app.main import DATABASE_PATH, app, initialize_database


class ToyCrmApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        Path(temp_db.name).unlink(missing_ok=True)

    def setUp(self):
        with sqlite3.connect(DATABASE_PATH) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(
                "DROP TABLE IF EXISTS sales; DROP TABLE IF EXISTS deals; "
                "DROP TABLE IF EXISTS products; DROP TABLE IF EXISTS clients;"
            )
        initialize_database()

    def test_seeded_data_and_pipeline_filters(self):
        clients = self.client.get("/clients")
        self.assertEqual(clients.status_code, 200)
        self.assertEqual(len(clients.json()), 9)

        hot_deals = self.client.get("/deals", params={"lead_temperature": "hot"})
        self.assertEqual(hot_deals.status_code, 200)
        self.assertEqual(len(hot_deals.json()), 5)
        self.assertEqual(self.client.get("/pipeline").json()["open_deal_count"], 9)

    def test_screenshot_api_routes_and_catalog(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Morning book", page.text)
        self.assertEqual(len(self.client.get("/api/products").json()), 10)
        hot_pipeline = self.client.get("/api/pipeline", params={"temperature": "hot"}).json()
        self.assertEqual(len(hot_pipeline["deals"]), 4)
        dashboard = self.client.get("/api/dashboard").json()
        self.assertEqual(dashboard["pipeline_value"], 52800)
        self.assertEqual(dashboard["sales_revenue"], 4836)

    def test_client_and_product_patch_routes(self):
        client = self.client.post(
            "/api/clients",
            json={
                "name": "Morgan Lee",
                "email": "morgan@toycorner.example",
                "company": "Toy Corner",
                "city": "Austin",
                "heat": "cold",
            },
        )
        self.assertEqual(client.status_code, 201)
        client_id = client.json()["id"]
        patched_client = self.client.patch(
            f"/api/clients/{client_id}",
            json={"heat": "hot", "city": "Dallas"},
        )
        self.assertEqual(patched_client.status_code, 200)
        self.assertEqual(patched_client.json()["heat"], "hot")
        self.assertEqual(patched_client.json()["city"], "Dallas")

        product = self.client.post(
            "/api/products",
            json={
                "sku": "TEST-TOY",
                "name": "Test Toy",
                "category": "games",
                "age_range": "6-8",
                "price": 12,
                "stock": 5,
            },
        )
        self.assertEqual(product.status_code, 201)
        patched_product = self.client.patch(
            f"/api/products/{product.json()['id']}",
            json={"stock": 3},
        )
        self.assertEqual(patched_product.json()["stock"], 3)

    def test_create_client_deal_and_sale(self):
        client = self.client.post(
            "/clients",
            json={"name": "Sam Toybuyer", "email": "sam@toybuyer.example", "company": "Toy Corner"},
        )
        self.assertEqual(client.status_code, 201)
        client_id = client.json()["id"]

        deal = self.client.post(
            "/deals",
            json={
                "client_id": client_id,
                "name": "Puzzle assortment",
                "product_category": "puzzles",
                "value": 500,
                "lead_temperature": "warm",
                "expected_close_date": date(2026, 8, 1).isoformat(),
            },
        )
        self.assertEqual(deal.status_code, 201)
        sale = self.client.post(
            "/sales",
            json={
                "client_id": client_id,
                "deal_id": deal.json()["id"],
                "amount": 125,
                "product": "Animal puzzle",
                "quantity": 5,
                "sold_on": "2026-06-02",
            },
        )
        self.assertEqual(sale.status_code, 201)
        updated = self.client.patch(
            f"/api/sales/{sale.json()['id']}",
            json={"order_status": "packed"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["order_status"], "packed")
        self.assertEqual(self.client.get("/dashboard").json()["sales_revenue"], 4961)

    def test_rejects_invalid_lead_and_missing_client(self):
        response = self.client.post(
            "/deals",
            json={"client_id": 9999, "name": "Bad deal", "product_category": "plush", "value": 20},
        )
        self.assertEqual(response.status_code, 404)

        invalid = self.client.post(
            "/deals",
            json={"client_id": 1, "name": "Bad lead", "product_category": "plush", "value": 20, "lead_temperature": "lukewarm"},
        )
        self.assertEqual(invalid.status_code, 422)


if __name__ == "__main__":
    unittest.main()
