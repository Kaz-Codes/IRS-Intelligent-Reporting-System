from pydantic import BaseModel, Field
from typing import Optional
from app.enums import (
    ContainerType, MovementType, ShiftingType, PaymentTerm,
    InvoicePaymentStatus,
    TruckingSource, VehicleTrackingStatus,
)
from datetime import date, datetime
from decimal import Decimal


class VehiclePackageRefSchema(BaseModel):
    package_id: Optional[str] = None


class VehicleImportRefSchema(BaseModel):
    consignment_id: Optional[str] = None


class VehicleContainerSchema(BaseModel):

    container_no: Optional[str] = Field(None, max_length=100)
    container_type: Optional[ContainerType] = None


class PackageContentSchema(BaseModel):
    item_name: Optional[str] = None
    quantity: Optional[float] = None


class JobSourceSchema(BaseModel):


    source: Optional[str] = None
    source_ref: Optional[str] = None


class TakenSourceSnapshotSchema(BaseModel):


    source_package_id: Optional[str] = None
    label: Optional[str] = None
    item_details: Optional[str] = None
    quantity: Optional[float] = None
    weight: Optional[float] = None
    
    
    contents: Optional[list[PackageContentSchema]] = None
    net_weight: Optional[float] = None
    gross_weight: Optional[float] = None
    length: Optional[float] = None
    width: Optional[float] = None
    height: Optional[float] = None


class VehicleItemAllocationSchema(BaseModel):
    
    item_id: Optional[str] = None
    quantity: Optional[float] = Field(None, ge=0)


    weight: Optional[float] = Field(None, ge=0)


class TruckingVehicleSchema(BaseModel):
    id: Optional[int] = None
    vehicle_number: Optional[str] = Field(None, max_length=50)
    vehicle_type: Optional[str] = Field(None, max_length=100)
    no_of_packages: Optional[int] = Field(None, ge=0)
    driver_phone: Optional[str] = Field(None, max_length=50)
    gross_weight: Optional[Decimal] = Field(None, ge=0)
    containers: Optional[list[VehicleContainerSchema]] = None
    
    
    container_no: Optional[str] = Field(None, max_length=100)
    container_type: Optional[ContainerType] = None
    tracking_status: Optional[VehicleTrackingStatus] = None


    quoted_freight: Optional[Decimal] = Field(None, ge=0)
    actual_freight: Optional[Decimal] = Field(None, ge=0)
    package_refs: Optional[list[VehiclePackageRefSchema]] = []
    import_consignment_refs: Optional[list[VehicleImportRefSchema]] = []
    item_allocations: Optional[list[VehicleItemAllocationSchema]] = []


class TruckingItemSchema(BaseModel):
    
    
    item_ref: Optional[str] = Field(None, max_length=100)
    item_details: Optional[str] = Field(None, max_length=500)
    quantity: Optional[float] = Field(None, ge=0)
    uom: Optional[str] = Field(None, max_length=50)


    pickups: Optional[list[str]] = None
    destinations: Optional[list[str]] = None
    pickup: Optional[str] = Field(None, max_length=255)
    destination: Optional[str] = Field(None, max_length=255)
    reference_no: Optional[str] = Field(None, max_length=100)


class TruckingInvoiceSchema(BaseModel):


    id: Optional[int] = None

    invoice_no: Optional[str] = Field(None, max_length=100)
    bill_generation_date: Optional[date] = None
    bill_submission: Optional[date] = None
    payment_date: Optional[date] = None
    payment_by: Optional[str] = Field(None, max_length=50)
    amount: Optional[Decimal] = Field(None, ge=0)
    
    
    payment_status: Optional[InvoicePaymentStatus] = None

    vehicle_ids: Optional[list[str]] = []


class TruckingConsignmentSchema(BaseModel):
    consignment_id: Optional[int] = None

    
    movement_type: Optional[MovementType] = None
    source: Optional[TruckingSource] = None
    source_ref: Optional[str] = Field(None, max_length=100)
    taken_at: Optional[datetime] = None
    taken_snapshot: Optional[list[TakenSourceSnapshotSchema]] = None
    
    
    sources: Optional[list[JobSourceSchema]] = None
    execution_date: Optional[date] = None
    transporter_name: Optional[str] = Field(None, max_length=255)
    shifting_type: Optional[ShiftingType] = None
    item_details: Optional[str] = Field(None, max_length=500)


    pickups: Optional[list[str]] = None
    destinations: Optional[list[str]] = None
    pickup: Optional[str] = Field(None, max_length=255)
    destination: Optional[str] = Field(None, max_length=255)
    reference_no: Optional[str] = Field(None, max_length=100)
    
    items: Optional[list[TruckingItemSchema]] = []

    
    quoted_freight: Optional[Decimal] = Field(None, ge=0)
    actual_freight: Optional[Decimal] = Field(None, ge=0)
    payment_term: Optional[PaymentTerm] = None
    detention: Optional[Decimal] = Field(None, ge=0)


    bill_builty_status: Optional[str] = Field(None, max_length=30)
    ledger_entry_status: Optional[str] = Field(None, max_length=30)
    bill_clearance_status: Optional[str] = Field(None, max_length=30)

    dispatch_note_date: Optional[date] = None
    eta_works: Optional[date] = None
    transit_days: Optional[int] = Field(None, ge=0)
    remarks: Optional[str] = Field(None, max_length=500)

    
    vehicles: Optional[list[TruckingVehicleSchema]] = []


    invoices: Optional[list[TruckingInvoiceSchema]] = []
