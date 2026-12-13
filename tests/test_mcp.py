import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


ROOT = Path(__file__).resolve().parents[1]


class CrmMcpTests(unittest.TestCase):
    def setUp(self):
        handle, self.database_path = tempfile.mkstemp(suffix=".db")
        os.close(handle)

    def tearDown(self):
        Path(self.database_path).unlink(missing_ok=True)

    def test_stdio_server_exposes_crm_crud(self):
        asyncio.run(self._exercise_server())

    async def _exercise_server(self):
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp_server"],
            env={"TOY_CRM_DATABASE": self.database_path},
            cwd=str(ROOT),
        )
        async with stdio_client(parameters) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools = await session.list_tools()
                names = {tool.name for tool in tools.tools}
                self.assertTrue({
                    "get_dashboard",
                    "get_pipeline",
                    "list_clients",
                    "create_client",
                    "update_client",
                    "delete_client",
                    "create_deal",
                    "update_deal",
                    "create_order",
                    "update_order",
                    "create_product",
                    "update_product",
                }.issubset(names))

                dashboard = await self._call(session, "get_dashboard", {})
                self.assertEqual(dashboard["pipeline_value"], 52800)

                client = await self._call(
                    session,
                    "create_client",
                    {"name": "MCP Buyer", "email": "mcp@toyshop.example", "company": "MCP Toy Shop"},
                )
                client_id = client["id"]
                edited_client = await self._call(
                    session, "update_client", {"client_id": client_id, "heat": "hot"}
                )
                self.assertEqual(edited_client["heat"], "hot")

                deal = await self._call(
                    session,
                    "create_deal",
                    {
                        "client_id": client_id,
                        "name": "MCP sample deal",
                        "product_category": "plush",
                        "value": 500,
                    },
                )
                changed_deal = await self._call(
                    session, "update_deal", {"deal_id": deal["id"], "stage": "proposal"}
                )
                self.assertEqual(changed_deal["stage"], "proposal")
                await self._call(session, "delete_deal", {"deal_id": deal["id"]})

                order = await self._call(
                    session,
                    "create_order",
                    {
                        "client_id": client_id,
                        "product": "MCP plush bundle",
                        "amount": 120,
                        "quantity": 4,
                    },
                )
                changed_order = await self._call(
                    session, "update_order", {"order_id": order["id"], "order_status": "packed"}
                )
                self.assertEqual(changed_order["order_status"], "packed")
                await self._call(session, "delete_order", {"order_id": order["id"]})
                await self._call(session, "delete_client", {"client_id": client_id})

                toy = await self._call(
                    session,
                    "create_product",
                    {
                        "sku": "MCP-TOY",
                        "name": "MCP test toy",
                        "category": "games",
                        "age_range": "6-8",
                        "price": 14,
                        "stock": 10,
                    },
                )
                changed_toy = await self._call(
                    session, "update_product", {"product_id": toy["id"], "stock": 7}
                )
                self.assertEqual(changed_toy["stock"], 7)
                await self._call(session, "delete_product", {"product_id": toy["id"]})

    async def _call(self, session, name, arguments):
        result = await session.call_tool(name, arguments)
        if result.is_error:
            self.fail(f"MCP tool {name} failed: {result.content}")
        structured_content = getattr(result, "structuredContent", None)
        if structured_content is None:
            structured_content = getattr(result, "structured_content", None)
        if structured_content is not None:
            return structured_content
        text = result.content[0].text
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text


if __name__ == "__main__":
    unittest.main()
