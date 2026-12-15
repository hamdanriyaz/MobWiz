import asyncio
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import api


class FakeCursor:
    def __init__(self, has_stock=True):
        self.has_stock = has_stock
        self.rowcount = 0
        self.result = None
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=()):
        normalized_query = " ".join(query.split())
        self.executed.append((normalized_query, params))
        if normalized_query.startswith("INSERT INTO orders"):
            self.result = (42,)
        elif normalized_query.startswith("UPDATE menu_items"):
            self.rowcount = 1 if self.has_stock else 0
        elif normalized_query.startswith("SELECT name, stock"):
            self.result = ("iPhone", 0)
        elif normalized_query.startswith("SELECT price"):
            self.result = (3499.0,)

    def fetchone(self):
        return self.result


class FakeConnection:
    def __init__(self, has_stock=True):
        self.cursor_instance = FakeCursor(has_stock)
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exception_type, *_):
        self.rolled_back = exception_type is not None
        self.committed = exception_type is None
        return False

    def cursor(self):
        return self.cursor_instance


class ApiAuthorizationTests(unittest.TestCase):
    @patch("api.provision_users")
    @patch("api.database_setup.setup_database")
    def test_api_routes_enforce_supabase_mapped_roles(
        self, setup_database, provision_users
    ):
        with TestClient(api.app) as client:
            self.assertEqual(client.get("/health").status_code, 200)

            self.assertEqual(client.get("/get-users").status_code, 401)

            with patch(
                "api.authenticate",
                return_value={"username": "cashier", "role": "cashier"},
            ):
                headers = {"Authorization": "Bearer test-token"}
                self.assertEqual(
                    client.get("/get-users", headers=headers).status_code, 403
                )
                with patch("api.manager.run_query", return_value=[]):
                    self.assertEqual(
                        client.get("/get-inventory", headers=headers).status_code,
                        200,
                    )

            with patch(
                "api.authenticate",
                return_value={"username": "manager", "role": "manager"},
            ):
                with patch(
                    "api.manager.run_query",
                    return_value=[("manager", "manager", "2026-01-01")],
                ):
                    users = client.get(
                        "/get-users",
                        headers={"Authorization": "Bearer test-token"},
                    )
                    self.assertEqual(users.status_code, 200)
                    self.assertEqual(users.json()["users"][0]["role"], "manager")

        setup_database.assert_called_once_with()
        provision_users.assert_called_once_with()

    def test_sale_deducts_one_unit_and_commits(self):
        connection = FakeConnection()
        with patch("api.manager.connect_db", return_value=connection):
            result = asyncio.run(
                api.complete_sale(
                    {
                        "items": [{"item_id": 7, "qty": 1}],
                        "total": 3499,
                        "tax": 0,
                        "discount": 0,
                    }
                )
            )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["order_id"], 42)
        self.assertTrue(connection.committed)
        stock_update = next(
            call for call in connection.cursor_instance.executed
            if call[0].startswith("UPDATE menu_items")
        )
        self.assertEqual(stock_update[1], (1, 7, 1))

    def test_sale_rejects_overselling_and_rolls_back(self):
        connection = FakeConnection(has_stock=False)
        with patch("api.manager.connect_db", return_value=connection):
            result = asyncio.run(
                api.complete_sale(
                    {
                        "items": [{"item_id": 7, "qty": 1}],
                        "total": 3499,
                        "tax": 0,
                        "discount": 0,
                    }
                )
            )

        self.assertEqual(result["status"], "error")
        self.assertIn("Not enough stock", result["message"])
        self.assertTrue(connection.rolled_back)


if __name__ == "__main__":
    unittest.main()
