"""Local demo accounts. No plaintext credential fallback."""
import hashlib
import hmac
import secrets


def _digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1,
                          maxmem=256*1024*1024, dklen=32)


def hash_password(password):
    salt = secrets.token_bytes(16)
    return f"scrypt-v1${salt.hex()}${_digest(password, salt).hex()}"


def verify_password(stored, password):
    try:
        version, salt, expected = stored.split("$")
        if version != "scrypt-v1":
            return False
        return hmac.compare_digest(bytes.fromhex(expected), _digest(password, bytes.fromhex(salt)))
    except (AttributeError, TypeError, ValueError):
        return False
