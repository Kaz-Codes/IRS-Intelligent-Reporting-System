from pydantic import BaseModel, Field
from typing import Optional
from app.enums import (
    LogisticsStatus, OrderType, Department, Incoterm, PackingStatus, ShipmentMode,
    DocumentationStatus,
    JobKind,
)
from datetime import date
from decimal import Decimal


class PackageAllocationSchema(BaseModel):
    id: Optional[str] = None
    itemId: Optional[str] = None


    quantity: Optional[float] = Field(None, ge=0)


class RemarkEntrySchema(BaseModel):
    id: Optional[str] = None
    text: Optional[str] = None
    authoredBy: Optional[str] = None
    authoredAt: Optional[str] = None
    system: Optional[bool] = False


class LogisticsJobItemSchema(BaseModel):
    id: Optional[int] = None
    item_name: Optional[str] = Field(None, max_length=500)
    quantity: Optional[Decimal] = Field(None, ge=0)
    net_weight: Optional[Decimal] = Field(None, ge=0)


class LogisticsJobSchema(BaseModel):
    id: Optional[int] = None
    job_no: Optional[str] = Field(None, max_length=100)
    component_detail: Optional[str] = Field(None, max_length=500)
    items: Optional[list[LogisticsJobItemSchema]] = []


class LogisticsPackageSchema(BaseModel):
    id: Optional[int] = None


    box_weight: Optional[Decimal] = Field(None, ge=0)
    
    box_length: Optional[Decimal] = Field(None, ge=0)
    box_width: Optional[Decimal] = Field(None, ge=0)
    box_height: Optional[Decimal] = Field(None, ge=0)
    allocations: Optional[list[PackageAllocationSchema]] = []


class LogisticsContainerSchema(BaseModel):
    id: Optional[int] = None
    container_no: Optional[str] = Field(None, max_length=100)
    container_type: Optional[str] = Field(None, max_length=100)


    package_ids: Optional[list[int]] = []


class LogisticsConsignmentSchema(BaseModel):
    consignment_id: Optional[int] = None

    
    order_type: Optional[OrderType] = None
    department: Optional[Department] = None


    job_kind: Optional[JobKind] = None
    shipment_mode: Optional[ShipmentMode] = None
    origin_country: Optional[str] = Field(None, max_length=255)
    origin_city: Optional[str] = Field(None, max_length=255)
    origin_province: Optional[str] = Field(None, max_length=255)
    mill: Optional[str] = Field(None, max_length=500)
    total_packages: Optional[int] = Field(None, ge=1)
    customer_name: Optional[str] = Field(None, max_length=255)
    mo_no: Optional[str] = Field(None, max_length=100)
    incoterm: Optional[Incoterm] = None
    customer_note: Optional[str] = Field(None, max_length=1000)


    batch_label: Optional[str] = Field(None, max_length=100)


    actual_rfd_date: Optional[date] = None
    
    first_rfd_date: Optional[date] = None


    colour_code: Optional[str] = Field(None, max_length=100)
    packing_works: Optional[list[str]] = None
    target_packing_date: Optional[date] = None
    packing_date: Optional[date] = None
    target_packing_material_mfg_date: Optional[date] = None
    actual_packing_material_mfg_date: Optional[date] = None
    quoted_packing_cost: Optional[Decimal] = Field(None, ge=0)
    packing_status: Optional[PackingStatus] = None

    
    bank_name: Optional[str] = Field(None, max_length=100)
    payment_term: Optional[str] = Field(None, max_length=100)
    
    
    doc_drafts_customer: DocumentationStatus = DocumentationStatus.PENDING
    doc_gen3: DocumentationStatus = DocumentationStatus.PENDING
    doc_gen4: DocumentationStatus = DocumentationStatus.PENDING
    doc_gen5: DocumentationStatus = DocumentationStatus.PENDING
    doc_fumigation_certificate: DocumentationStatus = DocumentationStatus.PENDING
    doc_certificate_of_origin: DocumentationStatus = DocumentationStatus.PENDING
    doc_dhl_courier: DocumentationStatus = DocumentationStatus.PENDING
    doc_insurance: DocumentationStatus = DocumentationStatus.PENDING
    doc_handed_over_to_reviewer: DocumentationStatus = DocumentationStatus.PENDING

    
    pol: Optional[str] = Field(None, max_length=255)
    pod: Optional[str] = Field(None, max_length=255)
    shipping_line: Optional[str] = Field(None, max_length=255)
    clearing_agent: Optional[str] = Field(None, max_length=255)
    booking_no: Optional[str] = Field(None, max_length=100)
    port_in_date: Optional[date] = None
    etd_sailing_date: Optional[date] = None
    cro_arrival_date: Optional[date] = None
    actual_arrival_date: Optional[date] = None

    
    hub_arrival_date: Optional[date] = None
    hub_stayed_days: Optional[int] = None
    cc_docs_date: Optional[date] = None
    shipping_agent: Optional[str] = Field(None, max_length=255)
    cut_off_date: Optional[date] = None
    stuffing_location: Optional[str] = Field(None, max_length=255)
    pickup_from: Optional[str] = Field(None, max_length=255)
    vessel_voyage: Optional[str] = Field(None, max_length=255)

    
    packing_cost: Optional[Decimal] = Field(None, ge=0)
    transportation_charges: Optional[Decimal] = Field(None, ge=0)
    container_detention: Optional[Decimal] = Field(None, ge=0)
    insurance: Optional[Decimal] = Field(None, ge=0)
    trucking_lhr_to_khi: Optional[Decimal] = Field(None, ge=0)
    fumigation_cost: Optional[Decimal] = Field(None, ge=0)
    lashing: Optional[Decimal] = Field(None, ge=0)
    
    hub_charges: Optional[Decimal] = Field(None, ge=0)
    hub_container_movement: Optional[Decimal] = Field(None, ge=0)
    custom_clearance_charges: Optional[Decimal] = Field(None, ge=0)
    port_charges: Optional[Decimal] = Field(None, ge=0)
    dhl_charges: Optional[Decimal] = Field(None, ge=0)
    sea_air_freight: Optional[Decimal] = Field(None, ge=0)
    
    
    quoted_sea_freight: Optional[Decimal] = Field(None, ge=0)
    
    fob_charges: Optional[Decimal] = Field(None, ge=0)
    
    lolo_yard_charges: Optional[Decimal] = Field(None, ge=0)
    dump_at_yard: Optional[Decimal] = Field(None, ge=0)
    dumping_freight: Optional[Decimal] = Field(None, ge=0)
    weighment_charges: Optional[Decimal] = Field(None, ge=0)
    loading_unloading_charges: Optional[Decimal] = Field(None, ge=0)
    port_return_charges: Optional[Decimal] = Field(None, ge=0)
    port_storage_charges: Optional[Decimal] = Field(None, ge=0)

    
    current_status: Optional[LogisticsStatus] = None
    effective_date: Optional[date] = None
    gate_out_date: Optional[date] = None
    sent_to_trucking: Optional[bool] = None
    remarks_log: Optional[list[RemarkEntrySchema]] = None

    
    jobs: Optional[list[LogisticsJobSchema]] = []
    packages: Optional[list[LogisticsPackageSchema]] = []
    containers: Optional[list[LogisticsContainerSchema]] = []
