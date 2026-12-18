from decimal import Decimal

from app.logistics.serializers import consignment_containers


def _item_key(value):
    text = str(value or "")
    if text.startswith("jobitem-"):
        text = text[len("jobitem-"):]
    return int(text) if text.isdigit() else None


def _live(rows):
    return [r for r in rows if not r.is_deleted]


def batch_sheet(c):


    from app.logistics.routes.export_consignments import HEADERS, export_row
    return list(HEADERS), [export_row(c)]


def _allocated(packages):

    out = {}
    for p in packages:
        for a in p.allocations or []:
            key = _item_key(a.get("itemId"))
            if key is not None and a.get("quantity") not in (None, ""):
                out[key] = out.get(key, Decimal("0")) + Decimal(str(a["quantity"]))
    return out


def items_sheet(c):
    headers = ["Job No.", "Component Detail", "Item", "Order Quantity", "Unit Weight (kg)",
               "Packed in This Batch", "Net Weight in This Batch (kg)"]
    packed = _allocated(_live(c.packages))
    rows = []
    for job in _live(c.order_group.jobs):
        items = _live(job.job_items)
        if not items:
            rows.append([job.job_no, job.component_detail, None, None, None, None, None])
        for it in items:
            qty = packed.get(it.id)
            rows.append([
                job.job_no, job.component_detail, it.item_name, it.quantity, it.unit_weight, qty,
                qty * it.unit_weight if qty is not None and it.unit_weight is not None else None,
            ])
    return headers, rows


def packages_sheet(c):
    headers = ["Package No.", "Box Length (in)", "Box Width (in)", "Box Height (in)",
               "Box Weight (kg)", "Net Weight (kg)", "Gross Weight (kg)",
               "Container No.", "Container Type", "Items Packed"]
    names = {it.id: it.item_name for job in c.order_group.jobs for it in job.job_items}
    rows = []
    for p in sorted(_live(c.packages), key=lambda p: p.id):
        contents = "; ".join(
            f"{names.get(_item_key(a.get('itemId')), 'Unknown item')} × {a.get('quantity')}"
            for a in (p.allocations or []) if a.get("quantity") not in (None, "", 0)
        )
        container = p.container if p.container is not None and not p.container.is_deleted else None
        rows.append([
            p.package_no, p.box_length, p.box_width, p.box_height,
            p.box_weight, p.box_net_weight, p.box_gross_weight,
            container.container_no if container else None,
            container.container_type if container else None,
            contents,
        ])
    return headers, rows


def containers_sheet(c):
    headers = ["Container No.", "Container Type", "Packages"]
    packages = _live(c.packages)
    rows = []
    for ct in consignment_containers(c):
        if ct.is_deleted:
            continue
        riding = [p.package_no or f"#{p.id}" for p in packages if p.container_id == ct.id]
        rows.append([ct.container_no, ct.container_type, ", ".join(riding)])
    return headers, rows


def batch_workbook(c):

    return [
        ("Batch", *batch_sheet(c)),
        ("Items", *items_sheet(c)),
        ("Packages", *packages_sheet(c)),
        ("Containers", *containers_sheet(c)),
    ]
