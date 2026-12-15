import os
import unittest
from unittest.mock import call, patch
from uuid import UUID

import supabase_auth


class SupabaseAuthTests(unittest.TestCase):
    @patch("supabase_auth._public_request")
    @patch("supabase_auth.inventory_manager.run_query")
    def test_login_maps_app_username_to_supabase_email(
        self, run_query, public_request
    ):
        run_query.return_value = [("manager@example.com", "manager")]
        public_request.return_value = {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "user": {"id": "auth-id"},
        }

        result = supabase_auth.login("manager", "secret-password")

        self.assertEqual(
            result,
            {
                "status": "success",
                "role": "manager",
                "token": "access-token",
                "refresh_token": "refresh-token",
            },
        )
        public_request.assert_called_once_with(
            "POST",
            "/auth/v1/token?grant_type=password",
            body={"email": "manager@example.com", "password": "secret-password"},
        )

    @patch("supabase_auth._public_request")
    @patch("supabase_auth.inventory_manager.run_query")
    def test_login_rejects_invalid_supabase_credentials(
        self, run_query, public_request
    ):
        run_query.return_value = [("cashier@example.com", "cashier")]
        public_request.side_effect = supabase_auth.SupabaseAuthError(400)

        self.assertIsNone(supabase_auth.login("cashier", "wrong-password"))

    @patch("supabase_auth._public_request")
    @patch("supabase_auth.inventory_manager.run_query")
    def test_authentication_uses_database_role_for_supabase_user(
        self, run_query, public_request
    ):
        user_id = "0e49ba58-97dd-44a7-a731-6e9a1fdfb1db"
        public_request.return_value = {"id": user_id}
        run_query.return_value = [("cashier", "cashier")]

        result = supabase_auth.authenticate("valid-access-token")

        self.assertEqual(result["username"], "cashier")
        self.assertEqual(result["role"], "cashier")
        self.assertEqual(run_query.call_args.args[1], (UUID(user_id),))
        public_request.assert_called_once_with(
            "GET",
            "/auth/v1/user",
            access_token="valid-access-token",
        )

    @patch("supabase_auth._admin_request")
    @patch("supabase_auth.inventory_manager.run_query")
    def test_provisioning_creates_and_links_initial_roles(
        self, run_query, admin_request
    ):
        original_env = {
            key: os.environ.get(key)
            for key in (
                "MOBWIZ_MANAGER_PASSWORD",
                "MOBWIZ_CASHIER_PASSWORD",
                "SUPABASE_URL",
                "SUPABASE_ANON_KEY",
                "SUPABASE_SERVICE_ROLE_KEY",
            )
        }
        os.environ.update(
            {
                "MOBWIZ_MANAGER_PASSWORD": "manager-password-12",
                "MOBWIZ_CASHIER_PASSWORD": "cashier-password-12",
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_ANON_KEY": "public-key",
                "SUPABASE_SERVICE_ROLE_KEY": "service-key",
            }
        )
        run_query.side_effect = [
            [
                ("manager", "manager@example.com", None),
                ("cashier", "cashier@example.com", None),
            ],
            [],
            [],
        ]
        admin_request.side_effect = [
            {"users": []},
            {"id": "0e49ba58-97dd-44a7-a731-6e9a1fdfb1db"},
            {"id": "86456398-ff9b-4adc-9ca4-081b51b1c17d"},
        ]

        try:
            supabase_auth.provision_users()
        finally:
            for key, value in original_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        self.assertEqual(admin_request.call_count, 3)
        self.assertEqual(run_query.call_count, 3)
        self.assertEqual(
            run_query.call_args_list[1].args[1],
            (UUID("0e49ba58-97dd-44a7-a731-6e9a1fdfb1db"), "manager"),
        )
        self.assertEqual(
            run_query.call_args_list[2].args[1],
            (UUID("86456398-ff9b-4adc-9ca4-081b51b1c17d"), "cashier"),
        )
        admin_request.assert_has_calls(
            [
                call(
                    "POST",
                    "/auth/v1/admin/users",
                    body={
                        "email": "manager@example.com",
                        "password": "manager-password-12",
                        "email_confirm": True,
                    },
                ),
                call(
                    "POST",
                    "/auth/v1/admin/users",
                    body={
                        "email": "cashier@example.com",
                        "password": "cashier-password-12",
                        "email_confirm": True,
                    },
                ),
            ]
        )


if __name__ == "__main__":
    unittest.main()
