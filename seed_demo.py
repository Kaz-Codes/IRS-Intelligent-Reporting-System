"""Populate an empty, local IRS demo database. Never delete or overwrite records."""
import os
from datetime import date, timedelta


def shipments(today):
    for i in range(12):
        yield i, today + timedelta(days=2*i-9), (
            "In Transit" if i >= 5 else "Under Custom Clearance"
        )


def main():
    from dotenv import load_dotenv
    load_dotenv()
    if os.environ.get("DB_NAME") != "irs_demo" or os.environ.get("DB_HOST") not in {"127.0.0.1", "localhost"}:
        raise SystemExit("Only a local irs_demo database is supported.")
    from sqlalchemy import select, text
    from app.main import SessionLocal, User
    from app.masters.models import Supplier, Branch, Item, Customer, Transporter
    from app.loading.schemas.stores_schemas import Stock, PurchasesData, Issuance
    from app.imports.models import ConsignmentBatchGroup, ConsignmentOrderItem, Consignment, ConsignmentItem
    from app.logistics.models import LogisticsOrderGroup, LogisticsConsignment
    from app.trucking.models import TruckingConsignment, TruckingVehicle

    with SessionLocal.begin() as db:
        if db.scalar(text("SELECT current_database()")) != "irs_demo":
            raise SystemExit("Wrong database.")
        db.execute(text("SELECT pg_advisory_xact_lock(73024)"))
        if any(db.scalar(select(m.id).limit(1)) is not None for m in
               (Supplier, Branch, Item, Customer, Transporter, Consignment, LogisticsOrderGroup, TruckingConsignment)):
            raise SystemExit("Demo data already present or database is not empty.")
        uid = db.scalars(select(User.id).where(User.is_admin.is_(True))).first()
        if uid is None:
            raise SystemExit("Set ADMIN_USERNAME and ADMIN_PASSWORD first.")
        branch = Branch(name="DemoCast (Pvt) Ltd.")
        carrier = Transporter(name="Demo Transport 1")
        suppliers = [Supplier(name=f"Demo Supplier {n}", country="Germany") for n in range(1, 5)]
        customer = Customer(name="Demo Customer 1")
        db.add_all([branch, carrier, customer, *suppliers])
        db.flush()
        today = date.today()
        day = timedelta(days=1)
        for i, eta, status in shipments(today):
            supplier = suppliers[i % 4]
            category = ("Bearings", "Seals", "Valves")[i % 3]
            item = Item(item_code=f"DEMO-{i+1:03}", name=f"{category} series {i+1}",
                        category=category, default_unit_of_measurement="PCS")
            db.add(item)
            db.flush()
            qty = (0, 8, 34, 80)[i % 4]
            common = dict(item_code=item.item_code, item_name=item.name, branch=branch.name)
            db.add(Stock(**common, hold_qty=0, stock_qty=qty, available_qty=qty,
                         available_amount=qty*500, stock_qty_amount=qty*500, reorder_level=15))
            for month in range(4):
                when = today - day*(30*month+i+1)
                ref = f"D-{month}-{i}"
                db.add(PurchasesData(**common, po_number="PO-"+ref, ref_no=ref,
                    po_date=when-day*7, required_d=when+day*(i%5-2), purchase=when,
                    qty=20, unit_price=500, amount=10000, uom="PCS", mop="Local Purchase",
                    supplier=supplier.name, sourcing_o="Demo Buyer"))
                db.add(Issuance(**common, issuance_code="IS-"+ref, quantity=3+i,
                    from_date=when, unit_price=500, total_price=(3+i)*500, department="Assembly"))
            cid = db.scalar(text("SELECT nextval(pg_get_serial_sequence('consignments', 'id'))"))
            group = ConsignmentBatchGroup(founding_consignment_id=cid, supplier_id=supplier.id,
                works_branch_id=branch.id, currency="USD", exchange_rate=280, origin="Germany",
                incoterm="FOB", consignment_type="Regular import", created_by_id=uid)
            db.add(group)
            db.flush()
            order = ConsignmentOrderItem(batch_group_id=group.id, item_id=item.id, item_code=item.item_code,
                item_name=item.name, ordered_quantity=20, allocated_quantity=20,
                unit_of_measurement="PCS", unit_price=10, branch_id=branch.id,
                requisition_date=today-40*day, required_date=eta+day*(i%5-2), reference_number=f"IMP-{i}")
            db.add_all([order, Consignment(id=cid, batch_group_id=group.id, po_date=today-30*day,
                mode_of_shipment="Sea freight FCL", etd=today-18*day, eta=eta, eta_works=eta+day*4,
                current_status=status, effective_date=min(today,eta), free_days_allowed=5,
                foreign_total=200, pkr_total=56000, record_state="submitted", created_by_id=uid)])
            db.flush()
            db.add(ConsignmentItem(consignment_id=cid, order_item_id=order.id, quantity=20, eta_works=eta+day*4))
            if i >= 5:
                continue
            job = TruckingConsignment(movement_type="Inbound", source="manual", reference_no=f"TR-{i}",
                execution_date=today-day*i, transporter_id=carrier.id, transporter_name=carrier.name,
                pickup="Demo Terminal", destination=branch.name, quoted_freight=25000, actual_freight=25000+500*i,
                record_state="submitted", created_by_id=uid)
            export = LogisticsOrderGroup(order_type="Export", department="General", shipment_mode="Regular",
                customer_id=customer.id, customer_name=customer.name, mo_no=f"MO-{i}", created_by_id=uid)
            db.add_all([job, export])
            db.flush()
            db.add(TruckingVehicle(consignment_id=job.id, vehicle_number=f"DEMO-{i}", no_of_packages=10))
            db.add(LogisticsConsignment(order_group_id=export.id, batch_no=1, booking_no=f"BK-{i}",
                packing_date=today-day*i, target_packing_date=today-day*(i+1), cut_off_date=today+day*3,
                etd_sailing_date=today+day*5, current_status="Under Packing", effective_date=today,
                record_state="submitted", created_by_id=uid))
    print("Seeded 12 imports, 48 purchases, 48 issues, 12 stock positions, 5 truck jobs and 5 exports.")


if __name__ == "__main__":
    main()
