import base64
import hashlib
import hmac
import json
import os
import time


TOKEN_SECRET = os.environ.get(
    "MOBWIZ_SECRET_KEY",
    "mobwiz-local-development-only-change-before-deploy",
).encode("utf-8")
TOKEN_TTL_SECONDS = 12 * 60 * 60
PASSWORD_ITERATIONS = 600_000


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password, stored_password):
    if not stored_password.startswith("pbkdf2_sha256$"):
        return hmac.compare_digest(
            password.encode("utf-8"), stored_password.encode("utf-8")
        ), True

    try:
        _, iterations, salt, expected = stored_password.split("$", 3)
        salt_bytes = base64.urlsafe_b64decode(salt.encode("ascii"))
        expected_bytes = base64.urlsafe_b64decode(expected.encode("ascii"))
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt_bytes, int(iterations)
        )
    except (ValueError, TypeError):
        return False, False
    return hmac.compare_digest(actual, expected_bytes), False


def _encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _decode(data):
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def create_access_token(username, role):
    header = _encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _encode(
        json.dumps(
            {
                "username": username,
                "role": role,
                "exp": int(time.time()) + TOKEN_TTL_SECONDS,
            }
        ).encode("utf-8")
    )
    signing_input = "{}.{}".format(header, payload).encode("ascii")
    signature = hmac.new(TOKEN_SECRET, signing_input, hashlib.sha256).digest()
    return "{}.{}.{}".format(header, payload, _encode(signature))


def verify_access_token(token):
    try:
        header, payload, signature = token.split(".")
        signing_input = "{}.{}".format(header, payload).encode("ascii")
        expected = hmac.new(TOKEN_SECRET, signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _decode(signature)):
            return None

        claims = json.loads(_decode(payload))
        if claims.get("exp", 0) <= int(time.time()):
            return None
        if claims.get("role") not in {"manager", "cashier"}:
            return None
        if not claims.get("username"):
            return None
        return claims
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None
