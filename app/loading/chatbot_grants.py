import os
import sys
from pathlib import Path

_CHATBOT_ROOT = Path(__file__).resolve().parents[2] / "chatbot_backend"
if str(_CHATBOT_ROOT) not in sys.path:
    sys.path.insert(0, str(_CHATBOT_ROOT))

from backend.database import roles  # noqa: E402
from backend.metadata.allowed_relations import ALLOWED_RELATIONS  # noqa: E402

ROLE_SETTING = "CHATBOT_RO_ROLE"
DEFAULT_ROLE = "chatbot_ro"


def role_name():
    return os.getenv(ROLE_SETTING) or DEFAULT_ROLE


def regrant_read_only(cursor, role=None, log=print):


    role = role or role_name()
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
    if cursor.fetchone() is None:
        log(f"chatbot grants: role {role} does not exist in this database; skipped")
        return []
    cursor.execute(roles.EXISTING_RELATIONS_SQL)
    existing = {row[0] for row in cursor.fetchall()}
    statements, _skipped = roles.select_grant_sql(role, ALLOWED_RELATIONS, existing)
    for statement in statements:
        cursor.execute(statement)
    log(f"chatbot grants: SELECT re-granted to {role} on {len(statements)} relations")
    return statements


def main():
    from app.loading.database_connection import connection, cursor

    cursor.execute("SELECT current_database()")
    print(f"database: {cursor.fetchone()[0]}")
    regrant_read_only(cursor)
    connection.commit()


if __name__ == "__main__":
    main()
