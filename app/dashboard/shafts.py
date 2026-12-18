from sqlalchemy import column, select, table

from app.imports.models import ConsignmentItem

SHAFT_LINES = table("v_import_shafts",
                    column("id"), column("consignment_id"), column("item_name"))
SHAFT_MATERIAL = table("v_import_shaft_material",
                       column("item_code"), column("name"))


def shaft_line_ids():

    return select(SHAFT_LINES.c.id)


def is_shaft_line():

    return ConsignmentItem.id.in_(shaft_line_ids())


def shaft_consignment_ids():

    return select(SHAFT_LINES.c.consignment_id).distinct()


def shaft_item_codes(names=None):

    query = select(SHAFT_MATERIAL.c.item_code)
    if names:
        query = query.where(SHAFT_MATERIAL.c.name.in_(list(names)))
    return query


def shaft_line_ids_named(names):

    return select(SHAFT_LINES.c.id).where(SHAFT_LINES.c.item_name.in_(list(names)))


def shaft_names(db, imports=True, catalogue=True):


    names = set()
    if imports:
        names.update(v for (v,) in db.execute(
            select(SHAFT_LINES.c.item_name).distinct()).all() if v)
    if catalogue:
        names.update(v for (v,) in db.execute(
            select(SHAFT_MATERIAL.c.name).distinct()).all() if v)
    return sorted(names)
