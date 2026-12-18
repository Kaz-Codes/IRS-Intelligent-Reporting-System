from pydantic import BaseModel, Field
from typing import Optional
from app.enums import (
    ConsignmentType, Currency, Incoterm, ModeOfShipment, PaymentInstrument,
    PaymentStatus, PriceBasis, RateSource, RequisitionType, Status,
    UnitOfMeasurement,
)
from datetime import date
from decimal import Decimal


class ConsignmentItemSchema(BaseModel):
    id : Optional[int] = None


    order_item_id : Optional[int] = None


    ordered_quantity : Optional[Decimal] = Field(None, ge=0)

    item_id : Optional[int] = None
    item_name : Optional[str] = Field(None, max_length=255)


    placeholder_name : Optional[str] = Field(None, max_length=255)
    item_code : Optional[str] = Field(None, max_length=100)
    hs_code : Optional[str] = Field(None, max_length=50)
    specification : Optional[str] = Field(None, max_length=500)
    quantity : Optional[Decimal] = Field(None, gt=0)
    unit_of_measurement : Optional[UnitOfMeasurement] = None
    batch_no : Optional[str] = Field(None, max_length=100)
    requisition_type : Optional[RequisitionType] = None
    unit_price : Optional[Decimal] = Field(None, gt=0)


    price_basis : Optional[PriceBasis] = None
    
    weight_unit_price : Optional[Decimal] = Field(None, gt=0)


    unit_weight : Optional[Decimal] = Field(None, gt=0)
    
    net_weight : Optional[Decimal] = Field(None, ge=0)
    gross_weight : Optional[Decimal] = Field(None, ge=0)
    length : Optional[Decimal] = Field(None, ge=0)
    width : Optional[Decimal] = Field(None, ge=0)
    height : Optional[Decimal] = Field(None, ge=0)
    elc : Optional[Decimal] = Field(None, ge=0)
    alc : Optional[Decimal] = Field(None, ge=0)
    reference_number : Optional[str] = Field(None, max_length=100)
    job_number : Optional[str] = Field(None, max_length=100)
    mo_number : Optional[str] = Field(None, max_length=100)
    description : Optional[str] = Field(None, max_length=500)


class ConsignmentPaymentSchema(BaseModel):
    id : Optional[int] = None
    retirement_date : Optional[date] = None
    value : Optional[Decimal] = Field(None, gt=0)
    payment_exchange_rate : Optional[Decimal] = Field(None, gt=0)
    bank_charges : Optional[Decimal] = Field(None, ge=0)
    status : Optional[PaymentStatus] = None
    bank_reference : Optional[str] = Field(None, max_length=100)


class ConsignmentAddendumSchema(BaseModel):


    id : Optional[int] = None
    addendum_date : Optional[date] = None
    reference : Optional[str] = Field(None, max_length=100)
    value : Optional[Decimal] = None
    description : Optional[str] = None
    bank_charges : Optional[Decimal] = Field(None, ge=0)


class ConsignmentSchema(BaseModel):
    
    consignment_id : Optional[int] = None
    branch_id : Optional[int] = None 
    supplier_id : Optional[int] = None
    origin : Optional[str] = Field(None, max_length=255)
    currency : Optional[Currency] = None
    consignment_type : Optional[ConsignmentType] = None
    incoterm : Optional[Incoterm] = None
    po_date : Optional[date] = None
    requisition_date : Optional[date] = None
    required_date : Optional[date] = None

    
    payment_instrument : Optional[PaymentInstrument] = None
    instrument_number : Optional[str] = Field(None, max_length=100)
    opening_or_retirement_date : Optional[date] = None
    works : Optional[str] = Field(None, max_length=255)
    exchange_rate : Optional[Decimal] = Field(None, ge = 0)
    rate_booked_on : Optional[date] = None
    rate_source : Optional[RateSource] = None


    insurance_amount : Optional[Decimal] = Field(None, ge=0)
    
    mode_of_shipment : Optional[ModeOfShipment] = None
    loading_port_id : Optional[int] = None
    delivery_port_id : Optional[int] = None
    cargo_readiness_date : Optional[date] = None
    etd : Optional[date] = None
    eta : Optional[date] = None
    eta_works : Optional[date] = None
    cause_of_revision : Optional[str] = None
    
    current_status : Optional[Status] = None
    effective_date : Optional[date] = None
    remarks : Optional[str] = Field(None, max_length=500)
    
    clearing_agent_id : Optional[int] = None
    gd_number : Optional[str] = Field(None, max_length=100)
    gd_filing_date : Optional[date] = None
    free_days_allowed : Optional[int] = Field(None, ge = 0)
    gate_out_date : Optional[date] = None
    demurrage_or_detention_paid : Optional[Decimal] = Field(None, ge = 0)
    container_detention : Optional[Decimal] = Field(None, ge = 0)
    
    items : Optional[list[ConsignmentItemSchema]] = []
    payments : Optional[list[ConsignmentPaymentSchema]] = []


    addenda : Optional[list[ConsignmentAddendumSchema]] = []


class BatchAllocationSchema(BaseModel):
    order_item_id : int
    
    
    quantity : Decimal = Field(gt=0)


class CreateBatchSchema(BaseModel):


    allocations : list[BatchAllocationSchema] = Field(min_length=1)
