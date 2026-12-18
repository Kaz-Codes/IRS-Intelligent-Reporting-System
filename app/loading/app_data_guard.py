OVERRIDE_FLAG = "--i-understand-app-data-will-be-lost"
FAMILY_HEADERS = {"logistics_": "logistics_order_groups", "trucking_": "trucking_consignments"}
ALLOWANCE = "interval '2 second'"


HISTORY_PARENT = {
    "logistics_change_history": "logistics_consignments",
    "logistics_status_history": "logistics_consignments",
    "trucking_change_history": "trucking_consignments",
}


def _q(name):
    return '"' + name.replace('"', '') + '"'


def _scalar(cursor, sql, params=()):
    cursor.execute(sql, params)
    return cursor.fetchone()[0]


def load_moment(cursor, header):

    cursor.execute(
        f"SELECT date_trunc('second', created_at) AS moment, count(*) AS n FROM {_q(header)} "
        "GROUP BY 1 ORDER BY n DESC, moment DESC LIMIT 1")
    row = cursor.fetchone()
    if row is None or row[1] <= 1:
        return None
    return row[0], row[1]


def _existing(cursor, tables):
    cursor.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_name = ANY(%s)", (list(tables),))
    return {r[0] for r in cursor.fetchall()}


def _has_column(cursor, table, column):
    return bool(_scalar(cursor,
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = %s AND column_name = %s",
                        (table, column)))


def app_rows(cursor, tables):

    present = _existing(cursor, tables)
    blocking, ignored, moments = {}, {}, {}
    for prefix, header in FAMILY_HEADERS.items():
        family = sorted(t for t in present if t.startswith(prefix))
        if not family:
            continue
        moment = load_moment(cursor, header) if header in present else None
        moments[prefix] = moment
        if moment is None:
            touched, params = "true", ()
        else:
            touched = (f"(created_at < %s OR created_at >= %s + {ALLOWANCE} "
                       f"OR updated_at > created_at + {ALLOWANCE})")
            params = (moment[0], moment[0])
        for table in family:
            if table in HISTORY_PARENT:
                parent = _q(HISTORY_PARENT[table])
                live = (f"EXISTS (SELECT 1 FROM {parent} p "
                        f"WHERE p.id = t.consignment_id AND p.is_deleted = false)")
            elif _has_column(cursor, table, "is_deleted"):
                live = "t.is_deleted = false"
            else:
                live = "true"
            base = f"SELECT count(*) FROM {_q(table)} t WHERE {touched}"
            alive = _scalar(cursor, f"{base} AND {live}", params)
            dead = _scalar(cursor, f"{base} AND NOT ({live})", params)
            if alive:
                blocking[table] = alive
            if dead:
                ignored[table] = dead
    return blocking, ignored, moments


def guard(cursor, tables, override):

    print("=" * 62)
    print("GUARD - has anybody entered logistics or trucking data through the app?")
    print("=" * 62)
    blocking, ignored, moments = app_rows(cursor, tables)
    for prefix, moment in moments.items():
        if moment is None:
            print(f"  {prefix}*: no load found - every row counts as app data")
        else:
            print(f"  {prefix}*: last load {moment[0]} ({moment[1]} header rows in that second)")

    if ignored:
        print("\n  IGNORED - soft-deleted, so work somebody chose to discard:")
        for table, count in ignored.items():
            print(f"    {count} row(s) in {table}")

    if not blocking:
        print("\n  PASS - no app-entered logistics or trucking data on a live record.")
        return True

    print()
    print("!" * 62)
    print("REFUSING - this would destroy logistics or trucking data entered through the app")
    print("!" * 62)
    for table, count in blocking.items():
        print(f"    {count} row(s) in {table} created or edited after the load")
    print()
    if override:
        print(f"  {OVERRIDE_FLAG} was given. Proceeding.")
        return True
    print("  Nothing has been changed. Either export that work first, or")
    print(f"  re-run with {OVERRIDE_FLAG} if it is genuinely disposable.")
    return False
