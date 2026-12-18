from datetime import datetime, timedelta, timezone


IDLE_TIMEOUT = timedelta(minutes=30)

_LAST_SEEN: dict[str, datetime] = {}


def touch(jti: str) -> None:

    _LAST_SEEN[jti] = datetime.now(timezone.utc)


def seed(jti: str) -> None:


    _LAST_SEEN[jti] = datetime.now(timezone.utc)


def is_idle(jti: str) -> bool:


    last = _LAST_SEEN.get(jti)
    if last is None:
        return False
    return (datetime.now(timezone.utc) - last) > IDLE_TIMEOUT


def forget(jti: str) -> None:


    _LAST_SEEN.pop(jti, None)
