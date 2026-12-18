import os
import sys

from sqlalchemy import JSON, bindparam, select, update

from app.notifications.catalogue import get_event
from app.notifications.emit import _templates, render
from app.notifications.scanner import _state_key_from_dedupe, item_label, reorder_label

EVENT_TYPES = {
    
    "inventory.below_reorder": "reorder",
    "inventory.stockout": "stockout",
}

SAMPLE = 10


def _individual(event):

    return (event["event_type"] in EVENT_TYPES
            and ":grouped:" not in (event["dedupe_key"] or ""))


def needs_name(event):

    return _individual(event) and not (event["payload"] or {}).get("item_name")


def needs_level(event):

    return _individual(event) and (event["payload"] or {}).get("reorder_level") is None


def is_affected(event):
    return needs_name(event) or needs_level(event)


def recover_key(event):

    state_key = _state_key_from_dedupe(event["dedupe_key"])
    if not state_key:
        return None
    parts = state_key.split(":", 2)
    if len(parts) != 3 or parts[0] != EVENT_TYPES[event["event_type"]]:
        return None
    _prefix, item_code, branch = parts
    if not item_code:
        return None
    return item_code, (branch or event.get("branch"))


def plan(events, master_names):


    fixes, failures = [], []
    for event in events:
        if not is_affected(event):
            continue
        payload = dict(event["payload"] or {})
        kinds = set()
        if needs_name(event):
            key = recover_key(event)
            if key is None:
                failures.append(event)
                continue
            item_code, branch = key
            payload["item_name"] = item_label(master_names.get(item_code), item_code)
            payload["item_code"] = item_code
            payload.setdefault("branch", branch)
            kinds.add("name")
        if needs_level(event):
            payload["reorder_level"] = reorder_label(None)
            kinds.add("reorder_level")
        title_template, body_template = _templates(get_event(event["event_type"]), None)
        fixes.append({
            "id": event["id"],
            "title": render(title_template, payload, event["event_type"]),
            "body": render(body_template, payload, event["event_type"]),
            "payload": payload,
            "was_title": event["title"],
            "kinds": kinds,
        })
    return fixes, failures


def update_statement():

    from app.notifications.models import NotificationEvent
    t = NotificationEvent.__table__
    return (
        update(t)
        .where(t.c.id == bindparam("event_id"))
        .values(
            title=bindparam("new_title"),
            body=bindparam("new_body"),
            payload=bindparam("new_payload", type_=JSON),
            
            updated_at=t.c.updated_at,
        )
    )


def fetch_events(conn):
    from app.notifications.models import NotificationEvent
    t = NotificationEvent.__table__
    rows = conn.execute(
        select(t.c.id, t.c.event_type, t.c.dedupe_key, t.c.branch, t.c.payload,
               t.c.title, t.c.body)
        .where(t.c.event_type.in_(EVENT_TYPES))
        .order_by(t.c.id)
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_master_names(conn, item_codes):
    from app.masters.models import Item
    if not item_codes:
        return {}
    rows = conn.execute(
        select(Item.item_code, Item.name).where(Item.item_code.in_(sorted(item_codes)))
    ).all()
    return {code: name for code, name in rows}


def write(conn, fixes):
    if fixes:
        conn.execute(update_statement(), [
            {"event_id": f["id"], "new_title": f["title"], "new_body": f["body"],
             "new_payload": f["payload"]}
            for f in fixes
        ])


def run(conn, apply, out=print):
    events = fetch_events(conn)
    named = [e for e in events if needs_name(e)]
    codes = {k[0] for k in (recover_key(e) for e in named) if k}
    fixes, failures = plan(events, fetch_master_names(conn, codes))
    by_id = {f["id"]: f for f in fixes}

    out(f"inventory events scanned : {len(events)}")

    for kind, label, found in (
        ("name", "name rendered None", named),
        ("reorder_level", "reorder level rendered None", [e for e in events if needs_level(e)]),
    ):
        repaired = [f for f in fixes if kind in f["kinds"]]
        out(f"\n-- {label} --")
        out(f"found                    : {len(found)}")
        for e in found[:SAMPLE]:
            out(f"   #{e['id']}  {e['title'] if kind == 'name' else e['body']}")
        out(f"repairable               : {len(repaired)}")
        for f in repaired[:SAMPLE]:
            out(f"   #{f['id']}  {f['title'] if kind == 'name' else by_id[f['id']]['body']}")

    share = (len(failures) / len(named) * 100) if named else 0.0
    out(f"\ncould not recover        : {len(failures)} ({share:.1f}% of names found)")
    for e in failures[:SAMPLE]:
        out(f"   #{e['id']}  dedupe_key={e['dedupe_key']!r}")

    if apply:
        write(conn, fixes)
        out(f"\nAPPLIED: {len(fixes)} event(s) rewritten.")
    else:
        out("\nDry run — nothing was written. Re-run with --apply to write.")
    return fixes, failures


def main():
    
    
    import app.accounts.models  # noqa: F401
    import app.masters.models  # noqa: F401
    import app.imports.models  # noqa: F401
    import app.logistics.models  # noqa: F401
    import app.trucking.models  # noqa: F401
    import app.logs.models  # noqa: F401
    import app.loading.schemas.stores_schemas  # noqa: F401
    import app.loading.schemas.transporter_ledger_schema  # noqa: F401
    import app.reports.models  # noqa: F401
    import app.notifications.models  # noqa: F401
    from app.database import engine

    apply = "--apply" in sys.argv
    print(f"database: {engine.url.database}  (DB_NAME={os.environ.get('DB_NAME')!r})")
    with engine.connect() as conn:
        run(conn, apply)
        if apply:
            conn.commit()
        else:
            conn.rollback()


if __name__ == "__main__":
    main()
