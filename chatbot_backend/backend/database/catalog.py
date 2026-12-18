from typing import Iterable, List

from sqlalchemy import text


def missing_relations(conn, names: Iterable[str]) -> List[str]:


    rows = conn.execute(
        text("SELECT n FROM unnest(CAST(:names AS text[])) AS n WHERE to_regclass(n) IS NULL"),
        {"names": list(names)},
    ).fetchall()
    return [r[0] for r in rows]
