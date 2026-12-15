import os
import uuid

import httpx

import inventory_manager


class SupabaseAuthError(RuntimeError):
    def __init__(self, status_code):
        super().__init__("Supabase Auth request failed")
        self.status_code = status_code


def _settings():
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "")
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not anon_key or not service_key:
        raise RuntimeError(
            "Set SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY"
        )
    return url, anon_key, service_key


def _request(method, path, *, key, access_token=None, body=None):
    url, _, _ = _settings()
    headers = {"apikey": key, "Content-Type": "application/json"}
    if access_token:
        headers["Authorization"] = "Bearer {}".format(access_token)
    try:
        response = httpx.request(
            method,
            "{}{}".format(url, path),
            headers=headers,
            json=body,
            timeout=10,
        )
    except httpx.HTTPError as error:
        raise SupabaseAuthError(503) from error
    if response.status_code >= 400:
        raise SupabaseAuthError(response.status_code)
    return response.json()


def _public_request(method, path, *, access_token=None, body=None):
    _, anon_key, _ = _settings()
    return _request(
        method,
        path,
        key=anon_key,
        access_token=access_token,
        body=body,
    )


def _admin_request(method, path, *, body=None):
    _, _, service_key = _settings()
    return _request(
        method,
        path,
        key=service_key,
        access_token=service_key,
        body=body,
    )


def login(username, password):
    users = inventory_manager.run_query(
        "SELECT email, role FROM app_users WHERE username = ?",
        (username,),
    )
    if not users:
        return None
    email, role = users[0]
    try:
        session = _public_request(
            "POST",
            "/auth/v1/token?grant_type=password",
            body={"email": email, "password": password or ""},
        )
    except SupabaseAuthError as error:
        if error.status_code in {400, 401}:
            return None
        raise
    if not session.get("access_token") or not session.get("user", {}).get("id"):
        raise SupabaseAuthError(502)
    return {
        "status": "success",
        "role": role,
        "token": session["access_token"],
        "refresh_token": session.get("refresh_token"),
    }


def refresh_session(refresh_token):
    if not isinstance(refresh_token, str) or not refresh_token:
        return None
    try:
        session = _public_request(
            "POST",
            "/auth/v1/token?grant_type=refresh_token",
            body={"refresh_token": refresh_token},
        )
    except SupabaseAuthError as error:
        if error.status_code in {400, 401}:
            return None
        raise
    if not session.get("access_token"):
        raise SupabaseAuthError(502)
    return {
        "token": session["access_token"],
        "refresh_token": session.get("refresh_token", refresh_token),
    }


def authenticate(access_token):
    try:
        user = _public_request(
            "GET",
            "/auth/v1/user",
            access_token=access_token,
        )
    except SupabaseAuthError as error:
        if error.status_code in {400, 401}:
            return None
        raise
    user_id = user.get("id")
    if not user_id:
        return None
    matches = inventory_manager.run_query(
        "SELECT username, role FROM app_users WHERE auth_user_id = ?",
        (uuid.UUID(user_id),),
    )
    if not matches:
        return None
    username, role = matches[0]
    return {"username": username, "role": role, "auth_user_id": user_id}


def provision_users():
    _, _, _ = _settings()
    profiles = inventory_manager.run_query(
        "SELECT username, email, auth_user_id FROM app_users ORDER BY username"
    )
    profiles_to_link = [
        profile for profile in profiles if not profile[2]
    ]
    if not profiles_to_link:
        return

    users_by_email = {}
    page = 1
    while True:
        response = _admin_request(
            "GET",
            "/auth/v1/admin/users?page={}&per_page=1000".format(page),
        )
        auth_users = response.get("users", [])
        users_by_email.update(
            {
                auth_user["email"].lower(): auth_user["id"]
                for auth_user in auth_users
                if auth_user.get("email") and auth_user.get("id")
            }
        )
        if len(auth_users) < 1000:
            break
        page += 1

    for username, email, auth_user_id in profiles_to_link:
        auth_user_id = users_by_email.get(email.lower())
        if not auth_user_id:
            password_key = "MOBWIZ_{}_PASSWORD".format(username.upper())
            password = os.environ.get(password_key, "")
            if len(password) < 12:
                raise RuntimeError("{} must be at least 12 characters".format(password_key))
            auth_user = _admin_request(
                "POST",
                "/auth/v1/admin/users",
                body={
                    "email": email,
                    "password": password,
                    "email_confirm": True,
                },
            )
            auth_user_id = auth_user.get("id")
            if not auth_user_id:
                raise SupabaseAuthError(502)
            users_by_email[email.lower()] = auth_user_id
        inventory_manager.run_query(
            """
            UPDATE app_users
            SET auth_user_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE username = ?
            """,
            (uuid.UUID(auth_user_id), username),
        )


def change_password(username, new_password):
    users = inventory_manager.run_query(
        "SELECT auth_user_id FROM app_users WHERE username = ?",
        (username,),
    )
    if not users or not users[0][0]:
        raise RuntimeError("The Supabase Auth account is not provisioned")
    _admin_request(
        "PUT",
        "/auth/v1/admin/users/{}".format(users[0][0]),
        body={"password": new_password},
    )
