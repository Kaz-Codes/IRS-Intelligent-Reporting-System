from sqlalchemy import and_, select, or_, func
from sqlalchemy.orm import joinedload
from app.loading.schemas.stores_schemas import PurchasesData
from app.masters.models import Item
from app.dashboard.period import coverage, PURCHASES_DATE_DEFAULT


DATE_FIELDS = {
    "po_date": PurchasesData.po_date,
    "purchase": PurchasesData.purchase,
}


DATE_FIELD_DEFAULT = PURCHASES_DATE_DEFAULT

DATE_FIELD_OPTIONS = [
    {"value": "po_date", "label": "PO date (ordered)"},
    {"value": "purchase", "label": "Purchase date (bought)"},
]


EXCLUDED_BRANCHES = ("HQ1", "NBL")


PURCHASES_IN_SCOPE = or_(PurchasesData.branch.is_(None),
                         PurchasesData.branch.notin_(EXCLUDED_BRANCHES))


def population_clause(branch_filtered=False):


    from app.dashboard.purchases.calculations import counts_in_value_sql
    return and_(PURCHASES_IN_SCOPE, counts_in_value_sql(branch_filtered))


def _exclude_branches(query, branch_filtered=False):


    return query.where(population_clause(branch_filtered))


def date_column(field):
    return DATE_FIELDS.get(field or DATE_FIELD_DEFAULT,
                           DATE_FIELDS[DATE_FIELD_DEFAULT])


def _distinct(db, column):


    return sorted(v for (v,) in
                  db.execute(select(column).where(population_clause(True)).distinct()).all()
                  if v)


def option_lists(db):
    return {
        "suppliers": _distinct(db, PurchasesData.supplier),
        "branches": _distinct(db, PurchasesData.branch),
        "sourcing_officers": _distinct(db, PurchasesData.sourcing_o),
        "mops": _distinct(db, PurchasesData.mop),
        "item_categories": sorted(
            v for (v,) in db.execute(
                select(Item.category)
                .join(PurchasesData, PurchasesData.item_code == Item.item_code)
                .where(population_clause(True))
                .distinct()
            ).all() if v
        ),
    }


def fetch_consignments(db):
    query = _exclude_branches(
        select(PurchasesData).options(joinedload(PurchasesData.item)))
    return db.execute(query).scalars().all()


def source_coverage(db, date_from, date_to, date_field=None):


    column = date_column(date_field)
    label = "PO date" if (date_field or DATE_FIELD_DEFAULT) == "po_date" else "purchase date"


    earliest, latest, total = db.execute(
        _exclude_branches(
            select(func.min(column), func.max(column), func.count(PurchasesData.id)))
    ).one()


    if date_from is None or date_to is None:
        in_period = total
    else:
        in_period = db.execute(
            _exclude_branches(select(func.count(PurchasesData.id)))
            .where(column.between(date_from, date_to))
        ).scalar_one()

    return coverage(earliest, latest, in_period, total, label)


def category_clause(category):


    from app.dashboard.purchases.calculations import UNCATEGORISED
    stated = PurchasesData.item.has(
        Item.category.isnot(None) & (Item.category != ""))
    return ~stated if category == UNCATEGORISED else (
        PurchasesData.item.has(Item.category == category))


def month_clause(month, date_field=None):


    primary = date_column(date_field)
    other = (DATE_FIELDS["purchase"] if primary is DATE_FIELDS["po_date"]
             else DATE_FIELDS["po_date"])
    return func.to_char(func.coalesce(primary, other), "YYYY-MM") == month


def fetch_filtered_consignments(
        db, supplier, branch, item_category, mop,
        sourcing_o, po_from_date, po_to_date, search,
        date_from=None, date_to=None, date_field=None,
        category=None, month=None, item_code=None
    ):


    query = _exclude_branches(
        select(PurchasesData).options(joinedload(PurchasesData.item)),
        branch_filtered=bool(branch))


    if date_from is not None and date_to is not None:
        query = query.where(date_column(date_field).between(date_from, date_to))

    if supplier:
        query = query.where(PurchasesData.supplier.in_(supplier))

    if branch:
        query = query.where(PurchasesData.branch.in_(branch))

    if mop:
        query = query.where(PurchasesData.mop.in_(mop))

    if sourcing_o:
        query = query.where(PurchasesData.sourcing_o.in_(sourcing_o))

    if item_category:
        query = query.where(PurchasesData.item.has(Item.category.in_(item_category)))

    if po_from_date:
        query = query.where(PurchasesData.po_date >= po_from_date)

    if po_to_date:
        query = query.where(PurchasesData.po_date <= po_to_date)

    if search:
        pattern = "%" + search.strip() + "%"
        query = query.where(
            or_(
                PurchasesData.item_name.ilike(pattern),
                PurchasesData.po_number.ilike(pattern),
                PurchasesData.ref_no.ilike(pattern),
                PurchasesData.supplier.ilike(pattern),
                PurchasesData.bill_no.ilike(pattern),
            )
        )


    if category is not None:
        query = query.where(category_clause(category))

    if month is not None:
        query = query.where(month_clause(month, date_field))

    if item_code is not None:
        query = query.where(PurchasesData.item_code == item_code)

    return db.execute(query).scalars().all()
