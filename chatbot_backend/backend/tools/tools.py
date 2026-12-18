import re
from typing import List

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from backend.config import SQL_ROW_LIMIT
from backend.metadata.allowed_relations import ALLOWED_RELATIONS


FORBIDDEN = (
    "insert", "update", "delete", "drop", "alter", "truncate", "create",
    "grant", "revoke", "comment", "merge", "call", "do", "copy", "vacuum",
    "refresh", "reindex", "listen", "notify", "execute", "prepare",
    "set", "reset", "begin", "commit", "rollback", "savepoint",
)

FORBIDDEN_RE = re.compile(r"\b(" + "|".join(FORBIDDEN) + r")\b", re.IGNORECASE)


DANGEROUS_FUNCTIONS_RE = re.compile(
    r"\b(pg_sleep|pg_read_file|pg_read_binary_file|pg_ls_dir|pg_stat_file|lo_import"
    r"|lo_export|lo_get|dblink|(?:query|cursor|table|schema|database)_to_xml\w*)\s*\(",
    re.IGNORECASE,
)


class UnsafeQueryError(ValueError):
    pass


def strip_sql_noise(sql: str) -> str:

    text = sql.strip()

    
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"```\s*$", "", text).strip()

    text = re.sub(r"--[^\n]*", " ", text)          
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)  
    return text.strip().rstrip(";").strip()


_STRING_LITERAL_RE = re.compile(r"'(?:[^']|'')*'")


def _mask_string_literals(sql: str) -> str:


    return _STRING_LITERAL_RE.sub(lambda m: "'" + " " * (len(m.group(0)) - 2) + "'", sql)


def validate_sql(sql: str) -> str:


    statement = strip_sql_noise(sql)

    if not statement:
        raise UnsafeQueryError("No SQL was produced.")


    masked = _mask_string_literals(statement)


    if ";" in masked:
        raise UnsafeQueryError("Only one statement is allowed.")

    if not re.match(r"^\s*(select|with)\b", statement, re.IGNORECASE):
        raise UnsafeQueryError("Only SELECT (or WITH ... SELECT) queries are allowed.")

    match = FORBIDDEN_RE.search(masked)
    if match:
        raise UnsafeQueryError(f"Disallowed keyword in query: {match.group(1).upper()}")

    if DANGEROUS_FUNCTIONS_RE.search(masked):
        raise UnsafeQueryError("Disallowed function in query.")

    _check_relations(statement)
    return statement


def _folded(identifier) -> str:

    return identifier.name if identifier.quoted else identifier.name.lower()


def _cte_name(cte) -> str:
    return _folded(cte.args["alias"].this)


def _ctes_in_scope(table) -> set:


    names = set()
    node = table
    while node.parent is not None:
        parent = node.parent
        if isinstance(node, exp.CTE):
            with_ = parent
            for cte in with_.expressions:
                if cte is node:
                    if with_.args.get("recursive"):
                        names.add(_cte_name(cte))
                    break
                names.add(_cte_name(cte))
            
            node = with_.parent
            if node is None:
                break
            continue
        with_ = parent.args.get("with_")
        if with_ is not None and node is not with_:
            names.update(_cte_name(cte) for cte in with_.expressions)
        node = parent
    return names


def _check_relations(statement: str) -> None:

    try:
        trees = sqlglot.parse(statement, read="postgres")
    except (ParseError, TokenError):
        raise UnsafeQueryError("The query could not be parsed.")
    if len(trees) != 1 or trees[0] is None:
        raise UnsafeQueryError("Only one statement is allowed.")

    for table in trees[0].find_all(exp.Table):
        identifier = table.args.get("this")
        
        
        if not isinstance(identifier, exp.Identifier):
            continue
        name = _folded(identifier)
        schema, catalog = table.args.get("db"), table.args.get("catalog")
        if catalog is not None or (schema is not None and _folded(schema) != "public"):
            raise UnsafeQueryError(
                f"Only tables in the public schema may be queried, not {table.sql('postgres')}."
            )
        if schema is None and name in _ctes_in_scope(table):
            continue
        if name not in ALLOWED_RELATIONS:
            raise UnsafeQueryError(f"The assistant cannot query {name}.")


def relations_read(statement: str) -> List[str]:


    try:
        trees = sqlglot.parse(statement, read="postgres")
    except (ParseError, TokenError):
        return []
    if len(trees) != 1 or trees[0] is None:
        return []
    names = set()
    for table in trees[0].find_all(exp.Table):
        identifier = table.args.get("this")
        if not isinstance(identifier, exp.Identifier):
            continue
        name = _folded(identifier)
        if table.args.get("db") is None and name in _ctes_in_scope(table):
            continue
        names.add(name)
    return sorted(names)


def enforce_limit(sql: str, limit: int = SQL_ROW_LIMIT) -> str:


    if limit <= 0:
        return sql
    if re.search(r"\blimit\s+\d+\s*$", sql, re.IGNORECASE):
        return sql
    return f"{sql}\nLIMIT {limit}"


_OUTER_LIMIT_RE = re.compile(
    r"\s+limit\s+\d+\s*(?:offset\s+\d+\s*)?$", re.IGNORECASE
)


def strip_outer_limit(sql: str) -> str:


    return _OUTER_LIMIT_RE.sub("", sql).rstrip()


def prepare_sql(
    sql: str, limit: int = SQL_ROW_LIMIT, strip_uncapped_limit: bool = False
) -> str:


    statement = validate_sql(sql)
    if limit <= 0:
        return strip_outer_limit(statement) if strip_uncapped_limit else statement
    return enforce_limit(statement, limit)
