import os


COOKIE_NAME = "access_token"

_TRUE = {"true", "1", "yes", "on"}


def cookie_secure() -> bool:
    return os.getenv("COOKIE_SECURE", "false").strip().lower() in _TRUE


def cookie_attributes() -> dict:
    return {
        "httponly": True,
        "samesite": "lax",
        "path": "/",
        "secure": cookie_secure(),
    }
