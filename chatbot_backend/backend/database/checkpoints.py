import sys
import threading
from collections import Counter
from typing import Callable, Dict, List, Optional

from sqlalchemy import text

from backend import config
from backend.config import get_app_engine
from backend.database import roles, traces


RETENTION_LOCK_KEY = 7_357_241_905
MISSING_GRACE_HOURS = 24
DAY_S = 24 * 3600
FIRST_RUN_DELAY_S = 600  

_STALE_THREADS = f"""
WITH threads AS (
    SELECT thread_id, max((checkpoint ->> 'ts')::timestamptz) AS last_ts
      FROM checkpoints GROUP BY thread_id
    UNION ALL SELECT DISTINCT thread_id, NULL::timestamptz FROM checkpoint_blobs
    UNION ALL SELECT DISTINCT thread_id, NULL::timestamptz FROM checkpoint_writes
), latest AS (
    SELECT thread_id, max(last_ts) AS last_ts FROM threads GROUP BY thread_id
)
SELECT l.thread_id,
       CASE WHEN c.thread_id IS NULL THEN 'missing'
            WHEN c.status <> 'active' THEN 'deleted'
            ELSE 'inactive' END AS reason
  FROM latest l
  LEFT JOIN chatbot_conversations c ON c.thread_id = l.thread_id
 WHERE (c.thread_id IS NULL
        AND (l.last_ts IS NULL
             OR l.last_ts < now() - make_interval(hours => :grace_hours)))
    OR c.status <> 'active'
    OR c.updated_at < now() - make_interval(days => :days)
"""


def _delete(conn, thread_ids: List[str]) -> int:
    removed = 0
    for table in roles.CHECKPOINT_TABLES:
        removed += conn.execute(
            text(f"DELETE FROM {table} WHERE thread_id = ANY(:ids)"), {"ids": thread_ids}
        ).rowcount or 0
    return removed


def delete_thread(thread_id: str) -> int:

    with get_app_engine().begin() as conn:
        return _delete(conn, [thread_id])


def run_retention(
    days: Optional[int] = None, trace_days: Optional[int] = None,
    cache_days: Optional[int] = None,
) -> Optional[Dict[str, int]]:


    from backend.tools import query_cache

    days = days or config.CHECKPOINT_RETENTION_DAYS
    trace_days = trace_days or config.TRACE_RETENTION_DAYS
    cache_days = cache_days or config.CACHE_RETENTION_DAYS
    with get_app_engine().begin() as conn:
        locked = conn.execute(
            text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": RETENTION_LOCK_KEY}
        ).scalar()
        if not locked:
            print("[checkpoint retention] another run is in progress; skipped", flush=True)
            return None
        stale = conn.execute(
            text(_STALE_THREADS), {"days": days, "grace_hours": MISSING_GRACE_HOURS}
        ).all()
        reasons = Counter(row.reason for row in stale)
        rows = _delete(conn, [row.thread_id for row in stale]) if stale else 0
        
        trace_rows = traces.delete_expired(conn, trace_days)
        cache_rows = query_cache.delete_expired(conn, cache_days)
    result = {
        "threads": len(stale),
        "inactive": reasons["inactive"],
        "deleted": reasons["deleted"],
        "missing": reasons["missing"],
        "rows": rows,
        "traces": trace_rows or 0,
        "cache": cache_rows or 0,
    }
    print(
        f"[checkpoint retention] removed {result['threads']} thread(s): "
        f"{result['inactive']} inactive over {days} days, {result['deleted']} deleted, "
        f"{result['missing']} without a conversation; {rows} row(s)",
        flush=True,
    )
    if trace_rows is None:
        print("[trace retention] no trace table; skipped", flush=True)
    else:
        print(f"[trace retention] removed {trace_rows} trace row(s) older than "
              f"{trace_days} days", flush=True)
    if cache_rows is None:
        print("[query cache retention] no query cache table; skipped", flush=True)
    else:
        print(f"[query cache retention] removed {cache_rows} cached quer(ies) unused for "
              f"{cache_days} days", flush=True)
    return result


def retention_loop(
    stop: threading.Event,
    runner: Callable[[], Optional[Dict[str, int]]] = run_retention,
    first_delay_s: float = FIRST_RUN_DELAY_S,
) -> None:

    delay = first_delay_s
    while not stop.wait(delay):
        try:
            runner()
        except Exception as exc:
            print(f"[checkpoint retention] failed: {type(exc).__name__}", flush=True)
        delay = DAY_S


def start_daily() -> threading.Event:

    stop = threading.Event()
    threading.Thread(
        target=retention_loop, args=(stop,), name="checkpoint-retention", daemon=True
    ).start()
    return stop


def main(argv: Optional[List[str]] = None) -> int:
    
    try:
        result = run_retention()
    except Exception as exc:
        print(f"[checkpoint retention] failed: {type(exc).__name__}", flush=True)
        return 1
    return 0 if result is not None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
