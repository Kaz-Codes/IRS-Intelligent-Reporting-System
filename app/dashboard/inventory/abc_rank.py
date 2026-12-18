from decimal import Decimal

from datetime import date

from app.dashboard.references import paginate, search_filter
from app.dashboard.inventory.calculations import (
    BELOW_REORDER, OUT_OF_STOCK, _money, _num, holds_available,
)
from app.imports.order_view import reference_label_from
from app.enums import ItemRank

RANKS = [ItemRank.A.value, ItemRank.B.value, ItemRank.C.value]


CHIPS = ["being_imported", "below_reorder", "out_of_stock"]


def rank_split(rows, imported_pairs=()):


    buckets = {
        rank: {"value": Decimal("0"), "positions": 0,
               "being_imported": 0, "below_reorder": 0, "out_of_stock": 0}
        for rank in RANKS
    }

    
    rank_of = {}

    for row in rows:
        rank = row.get("rank") or ItemRank.C.value
        if rank not in buckets:
            rank = ItemRank.C.value
        entry = buckets[rank]


        if holds_available(row):
            entry["value"] += _num(row.get("available_amount"))
            entry["positions"] += 1


        if row.get("stock_status") == OUT_OF_STOCK:
            entry["out_of_stock"] += 1
        elif row.get("stock_status") == BELOW_REORDER:
            entry["below_reorder"] += 1


        if row.get("item_code") and row.get("branch"):
            rank_of[(row["item_code"], row["branch"])] = rank


    for pair in imported_pairs:
        buckets[rank_of.get(pair, ItemRank.C.value)]["being_imported"] += 1

    total_value = sum((b["value"] for b in buckets.values()), Decimal("0"))

    return [
        {
            "rank": rank,
            "value": buckets[rank]["value"],
            "positions": buckets[rank]["positions"],
            "value_pct": (round(float(buckets[rank]["value"] / total_value * 100), 1)
                          if total_value else None),
            **{chip: buckets[rank][chip] for chip in CHIPS},
        }
        for rank in RANKS
    ]


def rank_map(rows):

    return {(r["item_code"], r["branch"]): (r.get("rank") or ItemRank.C.value)
            for r in rows if r.get("item_code") and r.get("branch")}


def with_rank(import_rows, rows):


    ranks = rank_map(rows)
    return [{**row, "rank": ranks.get((row["item_code"], row["branch"]),
                                      ItemRank.C.value)}
            for row in import_rows]


def of_rank(rows, rank):

    want = rank if rank in RANKS else ItemRank.C.value
    return [r for r in rows if (r.get("rank") or ItemRank.C.value) == want]


def positions_of_rank(rows, rank):

    want = rank if rank in RANKS else ItemRank.C.value
    return [r for r in rows
            if (r.get("rank") or ItemRank.C.value) == want]


def _spec(value):


    if value is None:
        return None
    return value if value.strip() not in ("", "-") else None


def _qty(value):
    if value is None:
        return "-"
    number = Decimal(str(value))
    return f"{number:,.0f}" if number == number.to_integral() else f"{number:,.3f}"


def stock_chip_references(rows, page=None, page_size=None, search=None):

    out = []
    for row in rows:
        out.append({
            "id": f'{row.get("item_code")}-{row.get("branch")}',
            "reference": row.get("item_code") or "(no code)",


            "detail": (row.get("name")
                       or (row.get("item") or "").split("|")[0].strip()
                       or row.get("item")),
            "meta": " · ".join(part for part in (
                _spec(row.get("specs")),
                row.get("branch"),


                f'available {_qty(row.get("available_qty"))}',
                f'reorder level {_qty(row.get("reorder_level"))}',
            ) if part) or None,
            "badge": _money(row.get("available_amount")),
            "sort": float(_num(row.get("available_amount"))),
        })
    out.sort(key=lambda r: r["sort"], reverse=True)
    for row in out:
        row.pop("sort")
    return paginate(search_filter(out, search), page, page_size)


def import_chip_references(rows, page=None, page_size=None, search=None):


    out = []
    for row in rows:
        eta = row.get("eta_works")
        out.append({
            "id": f'{row.get("item_code")}-{row.get("branch")}',
            "reference": row.get("item_code") or "(no code)",
            "detail": row.get("item_name"),
            "meta": " · ".join(part for part in (
                row.get("branch"),
                reference_label_from(row.get("payment_instrument"),
                                     row.get("instrument_number"),
                                     None, None, None)
                if row.get("instrument_number") else None,
                row.get("current_status"),
            ) if part) or None,
            "badge": f"ETA {eta.isoformat()}" if eta else "no ETA",
            "sort": eta or date.max,
        })
    out.sort(key=lambda r: r["sort"])
    for row in out:
        row.pop("sort")
    return paginate(search_filter(out, search), page, page_size)
