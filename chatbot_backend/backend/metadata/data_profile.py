import json
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import text

from backend.config import get_engine
from backend.database.catalog import missing_relations
from backend.metadata.allowed_relations import ALLOWED_RELATIONS

PROFILE_PATH = Path(__file__).with_name("data_profile.json")


FORMAT = 4


BRANCH_CODE_RELATION = "v_branch_aliases"


SUPPLIER_NAME_SQL = {
    "suppliers": "SELECT DISTINCT name FROM suppliers WHERE name IS NOT NULL",
    "purchases_data": "SELECT DISTINCT supplier FROM purchases_data WHERE supplier IS NOT NULL",
}

BRANCH_NAME_SQL = {
    "v_branch_aliases": "SELECT alias, branch_code FROM v_branch_aliases",
    "v_branches": "SELECT branch_name, branch_code FROM v_branches",
}


MAX_VOCABULARY = 25


PATCHY_BELOW = 0.95


TABLES = [
    "items", "suppliers", "branches", "ports", "clearing_agents", "customers",
    "stock", "issuance", "store_requisition", "purchases_data",
    "consignments", "consignment_items", "payments",
    "logistics_consignments", "logistics_items", "logistics_packages",
    "logistics_containers",
    "trucking_consignments", "trucking_vehicles",
]


def profiled_tables(conn) -> List[str]:


    allowed = [t for t in TABLES if t in ALLOWED_RELATIONS]
    missing = set(missing_relations(conn, allowed))
    return [t for t in allowed if t not in missing]


SKIP_COLUMNS = {"id", "is_deleted", "is_active", "is_verified", "is_locked",
                "created_by_id", "deleted_by_id", "created_at", "updated_at",
                "deleted_at"}


def _tables_with_updated_at(conn) -> set:


    try:
        rows = conn.execute(
            text(
                "SELECT table_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND column_name = 'updated_at'"
            )
        ).fetchall()
        return {r[0] for r in rows}
    except Exception:
        return set()


def _fingerprint(conn) -> str:


    stamped = _tables_with_updated_at(conn)
    parts = []
    for table in profiled_tables(conn):
        try:
            n = conn.execute(text(f"SELECT count(*) FROM {table}")).scalar()
        except Exception:
            parts.append(f"{table}:-1")
            continue

        touched = ""
        if table in stamped:
            try:
                touched = conn.execute(
                    text(f"SELECT MAX(updated_at) FROM {table}")
                ).scalar() or ""
            except Exception:
                touched = ""

        parts.append(f"{table}:{n}:{touched}")
    return "|".join(parts)


def _columns(conn, table: str) -> List[Dict[str, str]]:
    rows = conn.execute(
        text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = :t "
            "ORDER BY ordinal_position"
        ),
        {"t": table},
    ).fetchall()
    return [{"name": r[0], "type": r[1]} for r in rows]


def _branch_codes(conn) -> List[str]:


    try:
        rows = conn.execute(
            text(f"SELECT DISTINCT branch_code FROM {BRANCH_CODE_RELATION} "
                 "WHERE branch_code IS NOT NULL ORDER BY 1")
        ).fetchall()
    except Exception:
        return []
    return [str(r[0]) for r in rows]


def _branch_names(conn) -> List[Dict[str, str]]:


    out: List[Dict[str, str]] = []
    for relation, sql in BRANCH_NAME_SQL.items():
        if relation not in ALLOWED_RELATIONS or missing_relations(conn, [relation]):
            continue
        try:
            rows = conn.execute(text(sql + " WHERE branch_code IS NOT NULL")).fetchall()
        except Exception:
            continue
        out += [{"name": str(r[0]), "code": str(r[1])} for r in rows if r[0]]
    return out


def _supplier_names(conn) -> List[str]:

    out = set()
    for relation, sql in SUPPLIER_NAME_SQL.items():
        if relation not in ALLOWED_RELATIONS or missing_relations(conn, [relation]):
            continue
        try:
            out |= {str(r[0]).strip() for r in conn.execute(text(sql)).fetchall() if r[0]}
        except Exception:
            continue
    return sorted(n for n in out if n)


def _build(conn) -> Dict[str, Any]:
    profile: Dict[str, Any] = {
        "fingerprint": _fingerprint(conn),
        "format": FORMAT,
        "tables": {},
        "branch_codes": [],
        "branch_names": [],
        "supplier_names": [],
    }

    for table in profiled_tables(conn):
        try:
            total = conn.execute(text(f"SELECT count(*) FROM {table}")).scalar()
        except Exception:
            continue
        if not total:
            profile["tables"][table] = {"rows": 0, "vocabularies": {}, "patchy": {}}
            continue

        entry: Dict[str, Any] = {"rows": total, "vocabularies": {}, "patchy": {}}

        for col in _columns(conn, table):
            name, dtype = col["name"], col["type"]
            if name in SKIP_COLUMNS or name.endswith("_id"):
                continue

            if dtype in ("text", "character varying", "character"):


                try:
                    rows = conn.execute(
                        text(
                            f"SELECT {name} AS v, count(*) AS n FROM {table} "
                            f"WHERE {name} IS NOT NULL "
                            f"GROUP BY 1 ORDER BY 2 DESC LIMIT {MAX_VOCABULARY + 1}"
                        )
                    ).fetchall()
                except Exception:
                    continue
                if rows and len(rows) <= MAX_VOCABULARY:
                    entry["vocabularies"][name] = [
                        {"value": r[0], "rows": r[1]} for r in rows
                    ]

            elif dtype in ("numeric", "integer", "bigint", "double precision", "real"):
                try:
                    filled = conn.execute(
                        text(f"SELECT count({name}) FROM {table}")
                    ).scalar()
                except Exception:
                    continue
                rate = (filled or 0) / total
                if rate < PATCHY_BELOW:
                    entry["patchy"][name] = round(rate, 4)

        profile["tables"][table] = entry

    
    if (BRANCH_CODE_RELATION in ALLOWED_RELATIONS
            and not missing_relations(conn, [BRANCH_CODE_RELATION])):
        profile["branch_codes"] = _branch_codes(conn)
    profile["branch_names"] = _branch_names(conn)
    profile["supplier_names"] = _supplier_names(conn)

    return profile


def get_profile(force: bool = False) -> Dict[str, Any]:

    engine = get_engine()
    with engine.connect() as conn:
        current = _fingerprint(conn)

        if not force and PROFILE_PATH.exists():
            try:
                cached = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
                if (cached.get("fingerprint") == current
                        and cached.get("format") == FORMAT):
                    return cached
            except Exception:
                pass  

        profile = _build(conn)

    tmp = PROFILE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(profile, indent=2, default=str), encoding="utf-8")
    tmp.replace(PROFILE_PATH)
    return profile


def profile_text(max_chars: int = 9000) -> str:

    try:
        profile = get_profile()
    except Exception:
        return ""  

    lines = [
        "=== WHAT THE DATA ACTUALLY CONTAINS (read from the database) ===",
        "",
        "Generated from the live database, not written by hand. These are THE",
        "VALUES THAT EXIST. If a value you are about to filter on is not listed",
        "here, it is not in the data and your query will match zero rows and",
        "return a confident, wrong answer. Filter on what is listed.",
        "",
    ]

    for table, entry in profile.get("tables", {}).items():
        vocabularies = entry.get("vocabularies") or {}
        patchy = entry.get("patchy") or {}
        if not vocabularies and not patchy:
            continue

        lines.append(f"{table} ({entry.get('rows', 0):,} rows)")
        for col, values in vocabularies.items():
            rendered = " | ".join(f"'{v['value']}' {v['rows']:,}" for v in values)
            lines.append(f"    {col}: {rendered}")
        for col, rate in patchy.items():
            lines.append(
                f"    {col} is populated on {rate * 100:.0f}% of rows "
                f"- SUM skips the rest"
            )
        lines.append("")

    text_block = "\n".join(lines)
    if len(text_block) > max_chars:
        text_block = text_block[:max_chars].rsplit("\n", 1)[0] + "\n    ...(truncated)"
    return text_block


if __name__ == "__main__":
    import sys

    profile = get_profile(force="--force" in sys.argv)
    vocab = sum(len(t.get("vocabularies") or {}) for t in profile["tables"].values())
    patchy = sum(len(t.get("patchy") or {}) for t in profile["tables"].values())
    print(f"tables profiled : {len(profile['tables'])}")
    print(f"vocabularies    : {vocab}")
    print(f"patchy columns  : {patchy}")
    print(f"prompt block    : {len(profile_text()):,} chars")
    print(f"written to      : {PROFILE_PATH}")
