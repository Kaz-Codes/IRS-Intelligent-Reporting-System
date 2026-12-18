from decimal import Decimal, ROUND_DOWN


CENTS = Decimal("0.01")


def money(value):


    if value is None:
        return None
    return Decimal(str(value)).quantize(CENTS)


_money = money


def apportion(total, weights):


    count = len(weights)

    if count == 0:
        return []

    if total is None:
        return [None] * count

    total = _money(total)
    usable = [Decimal(str(w)) if w else Decimal("0") for w in weights]
    pool = sum(usable)

    if pool > 0:
        shares = [(total * w / pool).quantize(CENTS, rounding=ROUND_DOWN) for w in usable]
    else:
        equal = (total / count).quantize(CENTS, rounding=ROUND_DOWN)
        shares = [equal] * count


    remainder = total - sum(shares)
    if remainder:
        biggest = max(range(count), key=lambda i: (shares[i], -i))
        shares[biggest] += remainder

    return shares


WEIGHT_UNITS_IN_KG = {"kg": Decimal("1"), "ton": Decimal("1000")}


def is_weight_unit(uom):
    return (uom or "").strip().lower() in WEIGHT_UNITS_IN_KG


def _total_in_kg(item):


    if is_weight_unit(item.get("uom")) and item.get("gross_weight") is not None:
        return Decimal(str(item["gross_weight"]))

    quantity = item.get("quantity")
    if quantity is None:
        return None

    factor = WEIGHT_UNITS_IN_KG.get((item.get("uom") or "").strip().lower())
    return Decimal(str(quantity)) * (factor or Decimal("1"))


IMPORT_ITEM_PREFIX = "import:"


def import_item_key(source_item_id):
    return f"{IMPORT_ITEM_PREFIX}{source_item_id}"


def job_allocatable_items(consignment):


    items = {
        str(item.get("item_ref")): item
        for item in (consignment.items or [])
        if item.get("item_ref")
    }

    for line in (consignment.taken_snapshot or []):
        
        
        if line.get("source_package_id") or not line.get("source_item_id"):
            continue
        items[import_item_key(line["source_item_id"])] = {
            "item_details": line.get("label"),
            "quantity": line.get("quantity"),
            "uom": line.get("uom"),
            "gross_weight": line.get("gross_weight"),
        }

    return items


def over_allocated_items(consignment):


    items = job_allocatable_items(consignment)

    allocated = {}
    for link in consignment.vehicle_links:
        if link.is_deleted:
            continue
        for row in link.item_allocations or []:
            key = str(row.get("item_id"))
            if key not in items:
                continue
            field = "weight" if is_weight_unit(items[key].get("uom")) else "quantity"
            value = row.get(field)
            if value is None:
                continue
            allocated[key] = allocated.get(key, Decimal("0")) + Decimal(str(value))

    over = []
    for key, used in allocated.items():
        total = _total_in_kg(items[key])
        if total is not None and used > total:
            over.append((items[key].get("item_details") or key, used, total))

    return over


def over_allocation_message(consignment):


    over = over_allocated_items(consignment)
    if not over:
        return None

    return "; ".join(
        f"{name}: {used:g} allocated across the vehicles, but the trip has {total:g}"
        for name, used, total in over
    )
