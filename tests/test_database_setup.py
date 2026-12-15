import sys
import unittest
from unittest.mock import patch

import database_setup


class DatabaseConnectionTests(unittest.TestCase):
    @patch.dict(
        sys.modules,
        {"psycopg": unittest.mock.MagicMock()},
    )
    def test_transaction_pooler_removes_pgbouncer_parameter(self):
        import psycopg

        with patch.object(
            database_setup,
            "DATABASE_URL",
            "postgresql://postgres.project:secret@pooler.example:6543/postgres"
            "?pgbouncer=true",
        ):
            database_setup.connect_db()

        psycopg.connect.assert_called_once_with(
            "postgresql://postgres.project:secret@pooler.example:6543/postgres",
            sslmode="require",
            connect_timeout=10,
            prepare_threshold=None,
        )

    def test_direct_session_pooler_is_used_for_schema_setup(self):
        psycopg_mock = unittest.mock.MagicMock()
        with patch.dict(sys.modules, {"psycopg": psycopg_mock}):
            with patch.object(
                database_setup,
                "DIRECT_URL",
                "postgresql://postgres.project:secret@pooler.example:5432/postgres",
            ):
                database_setup.connect_direct_db()

        psycopg_mock.connect.assert_called_once_with(
            "postgresql://postgres.project:secret@pooler.example:5432/postgres",
            sslmode="require",
            connect_timeout=10,
            prepare_threshold=None,
        )


if __name__ == "__main__":
    unittest.main()
