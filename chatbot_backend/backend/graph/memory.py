import asyncio
from typing import Any, List, Optional

from langgraph.checkpoint.postgres.base import BasePostgresSaver

from backend import config
from backend.database import roles

LIBRARY = "langgraph-checkpoint-postgres"

REQUIRED_MIGRATION_VERSION = len(BasePostgresSaver.MIGRATIONS) - 1
LOOP_FLAG = "--loop backend.app.event_loop:new_event_loop"

_POOL_MAX = 4  

_saver: Optional[Any] = None
_pool: Optional[Any] = None


class CheckpointerStartupError(RuntimeError):
    pass


def app_conninfo() -> str:

    from psycopg.conninfo import make_conninfo

    return make_conninfo(
        host=config.DB_HOST, port=config.DB_PORT, dbname=config.DB_NAME,
        user=config.CHATBOT_APP_USER, password=config.CHATBOT_APP_PASSWORD,
        connect_timeout=config.DB_CONNECT_TIMEOUT_S,
        application_name="irs-assistant-memory",
    )


def require_supported_loop() -> None:
    proactor = getattr(asyncio, "ProactorEventLoop", None)
    if proactor is not None and isinstance(asyncio.get_running_loop(), proactor):
        raise CheckpointerStartupError(
            "Conversation memory needs a selector event loop: psycopg 3 cannot run "
            f"async on the Windows Proactor loop. Start uvicorn with {LOOP_FLAG}."
        )


async def check_schema(conn) -> None:

    needs_revision = (
        f"A new Alembic revision is needed for the installed {LIBRARY}; "
        "the service never creates or migrates these tables."
    )
    names = roles.CHECKPOINT_TABLES + (roles.CHECKPOINT_MIGRATIONS_TABLE,)
    async with conn.cursor() as cur:
        await cur.execute(
            "SELECT name FROM unnest(%s::text[]) AS name "
            "WHERE to_regclass('public.' || name) IS NULL",
            (list(names),),
        )
        missing = [row["name"] for row in await cur.fetchall()]
        if missing:
            raise CheckpointerStartupError(
                f"Conversation memory tables are missing: {', '.join(missing)}. "
                f"Run the Alembic revision that creates them. {needs_revision}"
            )
        await cur.execute(f"SELECT v FROM {roles.CHECKPOINT_MIGRATIONS_TABLE} ORDER BY v")
        recorded: List[int] = [row["v"] for row in await cur.fetchall()]
    expected = list(range(REQUIRED_MIGRATION_VERSION + 1))
    if recorded != expected:
        latest = recorded[-1] if recorded else None
        raise CheckpointerStartupError(
            f"checkpoint_migrations records version {latest} ({len(recorded)} steps); "
            f"the installed library expects version {REQUIRED_MIGRATION_VERSION} "
            f"({len(expected)} steps). {needs_revision}"
        )


async def get_checkpointer():


    global _saver, _pool
    if _saver is not None:
        return _saver
    require_supported_loop()

    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import AsyncConnectionPool

    pool = AsyncConnectionPool(
        app_conninfo(),
        min_size=1,
        max_size=_POOL_MAX,
        open=False,
        
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        check=AsyncConnectionPool.check_connection,
        name="assistant-memory",
    )
    try:
        await pool.open(wait=True, timeout=config.DB_CONNECT_TIMEOUT_S)
        async with pool.connection() as conn:
            await check_schema(conn)
    except CheckpointerStartupError:
        await pool.close()
        raise
    except Exception as exc:
        await pool.close()


        raise CheckpointerStartupError(
            f"Could not open conversation memory as {config.CHATBOT_APP_USER} on "
            f"{config.DB_HOST}/{config.DB_NAME}: {type(exc).__name__}"
        ) from None

    _pool, _saver = pool, AsyncPostgresSaver(pool)
    return _saver


async def close_checkpointer() -> None:
    global _saver, _pool
    pool, _saver, _pool = _pool, None, None
    if pool is not None:
        await pool.close()


def memory_checkpointer():

    from langgraph.checkpoint.memory import InMemorySaver

    return InMemorySaver()
