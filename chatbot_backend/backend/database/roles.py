import re
from typing import Iterable, List, Set, Tuple

CHAT_TABLES = ("chatbot_conversations", "chatbot_messages")
CHAT_SEQUENCES = ("chatbot_messages_id_seq",)


CHECKPOINT_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")
CHECKPOINT_MIGRATIONS_TABLE = "checkpoint_migrations"


TRACE_TABLE = "chatbot_traces"
TRACE_SEQUENCE = "chatbot_traces_id_seq"
FEEDBACK_TABLE = "chatbot_feedback"


PREFERENCE_TABLE = "chatbot_user_preferences"
PREFERENCE_SEQUENCE = "chatbot_user_preferences_id_seq"


QUERY_CACHE_TABLE = "chatbot_query_cache"
QUERY_CACHE_SEQUENCE = "chatbot_query_cache_id_seq"


EXISTING_RELATIONS_SQL = (
    "SELECT c.relname FROM pg_class c "
    "JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'v', 'm', 'p', 'S')"
)

_NAME = re.compile(r"[a-z_][a-z0-9_]*")


def _ident(name: str) -> str:
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise ValueError(f"not a safe identifier: {name!r}")
    return f'"{name}"'


def create_roles_sql(ro_role: str, app_role: str) -> List[str]:

    out = []
    for role in (ro_role, app_role):
        quoted = _ident(role)
        out.append(
            "DO $$ BEGIN "
            f"IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN "
            f"CREATE ROLE {quoted} NOLOGIN; "
            "END IF; END $$"
        )
    return out


def select_grant_sql(
    ro_role: str, relations: Iterable[str], existing: Set[str]
) -> Tuple[List[str], List[str]]:


    ro = _ident(ro_role)
    statements: List[str] = []
    skipped: List[str] = []
    for name in sorted(relations):
        if name in existing:
            statements.append(f"GRANT SELECT ON {_ident(name)} TO {ro}")
        else:
            skipped.append(name)
    return statements, skipped


def revoke_select_sql(ro_role: str, relations: Iterable[str], existing: Set[str]) -> List[str]:

    ro = _ident(ro_role)
    return [f"REVOKE SELECT ON {_ident(name)} FROM {ro}"
            for name in sorted(relations) if name in existing]


def grant_sql(
    ro_role: str,
    app_role: str,
    database: str,
    relations: Iterable[str],
    existing: Set[str],
) -> Tuple[List[str], List[str]]:


    ro, app, db = _ident(ro_role), _ident(app_role), _ident(database)
    statements: List[str] = []

    statements += [
        f"GRANT CONNECT ON DATABASE {db} TO {ro}",
        f"GRANT USAGE ON SCHEMA public TO {ro}",
    ]
    selects, skipped = select_grant_sql(ro_role, relations, existing)
    statements += selects
    statements += [
        f"ALTER ROLE {ro} SET default_transaction_read_only = on",
        f"ALTER ROLE {ro} SET statement_timeout = '30s'",
    ]

    statements += [
        f"GRANT CONNECT ON DATABASE {db} TO {app}",
        f"GRANT USAGE ON SCHEMA public TO {app}",
    ]
    for name in CHAT_TABLES:
        if name in existing:
            statements.append(f"GRANT SELECT, INSERT, UPDATE ON {_ident(name)} TO {app}")
        else:
            skipped.append(name)
    for name in CHAT_SEQUENCES:
        if name in existing:
            statements.append(f"GRANT USAGE, SELECT ON SEQUENCE {_ident(name)} TO {app}")
        else:
            skipped.append(name)

    return statements, skipped


def checkpoint_grant_sql(app_role: str) -> List[str]:

    app = _ident(app_role)
    statements = [f"GRANT SELECT, INSERT, UPDATE, DELETE ON {_ident(name)} TO {app}"
                  for name in CHECKPOINT_TABLES]
    statements.append(f"GRANT SELECT ON {_ident(CHECKPOINT_MIGRATIONS_TABLE)} TO {app}")
    return statements


def trace_grant_sql(app_role: str) -> List[str]:

    app = _ident(app_role)
    return [
        f"GRANT SELECT, INSERT, DELETE ON {_ident(TRACE_TABLE)} TO {app}",
        f"GRANT USAGE, SELECT ON SEQUENCE {_ident(TRACE_SEQUENCE)} TO {app}",
        f"GRANT SELECT, INSERT, UPDATE ON {_ident(FEEDBACK_TABLE)} TO {app}",
    ]


def preference_grant_sql(app_role: str) -> List[str]:

    app = _ident(app_role)
    return [
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {_ident(PREFERENCE_TABLE)} TO {app}",
        f"GRANT USAGE, SELECT ON SEQUENCE {_ident(PREFERENCE_SEQUENCE)} TO {app}",
    ]


def query_cache_grant_sql(app_role: str) -> List[str]:

    app = _ident(app_role)
    return [
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {_ident(QUERY_CACHE_TABLE)} TO {app}",
        f"GRANT USAGE, SELECT ON SEQUENCE {_ident(QUERY_CACHE_SEQUENCE)} TO {app}",
    ]


def revoke_sql(ro_role: str, app_role: str, database: str) -> List[str]:


    db = _ident(database)
    out = []
    for role in (ro_role, app_role):
        quoted = _ident(role)
        out += [
            f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {quoted}",
            f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {quoted}",
            f"REVOKE ALL ON SCHEMA public FROM {quoted}",
            f"REVOKE CONNECT ON DATABASE {db} FROM {quoted}",
        ]
    for role in (ro_role, app_role):
        quoted = _ident(role)
        out.append(
            "DO $$ BEGIN "
            f"IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN "
            f"DROP ROLE {quoted}; "
            "END IF; "
            "EXCEPTION WHEN dependent_objects_still_exist THEN "
            f"RAISE NOTICE 'role {role} still owns or holds objects; not dropped'; "
            "END $$"
        )
    return out
