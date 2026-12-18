from app.dashboard.inventory import abc_rank as abc
from app.dashboard.inventory.calculations import (
    kpis,
    stock_health_split, derive_stock_status, derive_reorder_status, days_of_stock,
    derive_movement, movement_class, movement_kpis, movement_split,
    movement_by_branch, stock_days,
    item_references, items_where, movement_references,
    MOVE_FAST, MOVE_DEAD, OUT_OF_STOCK, BELOW_REORDER,
)


def serialize_row(stock, consumption, reorder_levels, issuance=None,
                  purchase_map=None, from_12m=None):
    item = stock.item
    key = (stock.item_code, stock.branch)
    avg_daily = consumption.get(key)
    issued = (issuance or {}).get(key) or {"v12": None, "v3": None}


    reorder_level = reorder_levels.get(key)
    if reorder_level is None:
        reorder_level = stock.reorder_level


    last_purchase = (purchase_map or {}).get(key)
    recently_purchased = (
        from_12m is not None
        and last_purchase is not None
        and last_purchase >= from_12m
    )

    return {
        "item_code": stock.item_code,
        "item": stock.item_name,
        "branch": stock.branch,
        
        
        "rank": stock.rank,


        "name": item.name if item else None,
        "item_category": item.category if item else None,
        "specs": item.default_specification if item else None,
        "available_qty": stock.available_qty,
        "hold_qty": stock.hold_qty,
        "reorder_level": reorder_level,


        "stock_qty_amount": stock.stock_qty_amount,
        "available_amount": stock.available_amount,
        "stock_status": derive_stock_status(stock.available_qty, reorder_level),
        "reorder_status": derive_reorder_status(stock.available_qty, reorder_level),
        "days_of_stock": days_of_stock(stock.available_qty, avg_daily),


        "issued_value_12m": issued["v12"],
        "issued_value_3m": issued["v3"],


        "branches": [stock.branch] if stock.branch else [],
        "movement": derive_movement(
            issued["v3"], issued["v12"], stock.available_qty, recently_purchased
        ),
    }


def serialize_rows(stocks, consumption, reorder_levels, issuance=None,
                   purchase_map=None, from_12m=None):
    issuance = issuance or {}
    return [
        serialize_row(stock, consumption, reorder_levels, issuance,
                      purchase_map, from_12m)
        for stock in stocks
    ]


def _rank_references(positions, imported_rows):


    tagged = abc.with_rank(imported_rows, positions)
    by_rank = {rank: abc.of_rank(positions, rank) for rank in abc.RANKS}
    imports_by_rank = {rank: abc.of_rank(tagged, rank) for rank in abc.RANKS}

    return {
        rank: {
            "below_reorder": abc.stock_chip_references(
                [r for r in by_rank[rank] if r["stock_status"] == BELOW_REORDER]),
            "out_of_stock": abc.stock_chip_references(
                [r for r in by_rank[rank] if r["stock_status"] == OUT_OF_STOCK]),
            "being_imported": abc.import_chip_references(imports_by_rank[rank]),
        }
        for rank in abc.RANKS
    }


def serialize_inventory_dashboard(rows, windows, issuance=None,
                                  issuance_references=None, purchase_map=None,
                                  item_issuance=None, imported_rows=None):


    positions = rows

    return {
        "kpis": kpis(positions),
        
        
        "issuance": issuance,
        
        
        "references": {
            "items": item_references(positions),
            "dead": item_references(
                items_where(positions, lambda i: movement_class(i) == MOVE_DEAD)
            ),
            "fast": item_references(
                items_where(positions, lambda i: movement_class(i) == MOVE_FAST)
            ),
            "issued_12m": item_references(
                items_where(positions, lambda i: i["issued_value_12m"]),
                badge_key="issued_value_12m",
            ),
            "issued_3m": item_references(
                items_where(positions, lambda i: i["issued_value_3m"]),
                badge_key="issued_value_3m",
            ),
            "out_of_stock": item_references(
                items_where(positions, lambda i: i["stock_status"] == OUT_OF_STOCK)
            ),
            "below_reorder": item_references(
                items_where(positions, lambda i: i["stock_status"] == BELOW_REORDER)
            ),
            "issuance": issuance_references,
            
            
            "movement": movement_references(positions),
            
            
            "rank": _rank_references(positions, imported_rows or []),
        },
        "movement_kpis": movement_kpis(positions, windows["days_12m"], windows["days_3m"]),
        "stock_days": stock_days(rows, windows["days_12m"]),
        "stock_health": stock_health_split(positions),
        "movement_split": movement_split(positions),


        "rank_split": abc.rank_split(
            positions,
            {(r["item_code"], r["branch"]) for r in (imported_rows or [])}),
        
        
        "movement_by_branch": movement_by_branch(rows),
        
        
        "issuance_windows": {
            "latest_issuance": windows["latest"],
            "from_12m": windows["from_12m"],
            "from_3m": windows["from_3m"],
        },
    }
