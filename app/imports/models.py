from datetime import date, datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING

from app.database import Base
from app.models_mixins import TimestampMixin

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, text,
)
from sqlalchemy.orm import (
    Mapped, mapped_column, relationship, declarative_mixin,
)


if TYPE_CHECKING:
    from app.masters.models import Branch, Supplier, Port, ClearingAgent, Item
    from app.accounts.models import User


class ConsignmentBatchGroup(Base, TimestampMixin):
    __tablename__ = "consignment_batch_groups"

    id: Mapped[int] = mapped_column(primary_key=True)


    founding_consignment_id: Mapped[int] = mapped_column(


        ForeignKey("consignments.id", ondelete="RESTRICT",
                   deferrable=True, initially="DEFERRED", use_alter=True),
        nullable=False,
        index=True
    )


    batches_ever: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default=text("1"),
        nullable=False
    )


    supplier_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"),
        nullable=True
    )

    origin: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    currency: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True
    )

    consignment_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )

    incoterm: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True
    )

    payment_instrument: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )

    instrument_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    exchange_rate: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 6),
        nullable=True
    )

    rate_booked_on: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    rate_source: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )


    works_branch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("branches.id", ondelete="SET NULL"),
        nullable=True
    )


    insurance_amount: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(20, 2),
        nullable=True
    )

    
    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
        index=True
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    deleted_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )


    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True
    )


    batches: Mapped[list["Consignment"]] = relationship(
        back_populates="batch_group",
        foreign_keys="Consignment.batch_group_id"
    )

    founding_consignment: Mapped["Consignment"] = relationship(
        foreign_keys=[founding_consignment_id]
    )


    payments: Mapped[list["Payment"]] = relationship(
        back_populates="batch_group",
        cascade="all, delete-orphan",
        foreign_keys="Payment.batch_group_id",
    )


    addenda: Mapped[list["PaymentAddendum"]] = relationship(
        back_populates="batch_group",
        cascade="all, delete-orphan",
    )

    order_items: Mapped[list["ConsignmentOrderItem"]] = relationship(
        back_populates="batch_group",
        cascade="all, delete-orphan"
    )

    supplier: Mapped[Optional["Supplier"]] = relationship(
        back_populates="consignment_groups"
    )

    works_branch: Mapped[Optional["Branch"]] = relationship(
        back_populates="consignment_groups"
    )

    created_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[created_by_id]
    )

    deleted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[deleted_by_id]
    )


class ConsignmentOrderItem(Base, TimestampMixin):
    __tablename__ = "consignment_order_items"

    __table_args__ = (


        CheckConstraint(
            "allocated_quantity <= ordered_quantity",
            name="ck_allocation_within_order",
        ),


        CheckConstraint(
            "ordered_quantity >= 0",
            name="ck_order_item_ordered_quantity_non_negative",
        ),
        CheckConstraint(
            "allocated_quantity >= 0",
            name="ck_order_item_allocated_quantity_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    batch_group_id: Mapped[int] = mapped_column(
        ForeignKey("consignment_batch_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    
    item_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("items.id", ondelete="SET NULL"),
        nullable=True
    )

    item_code: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    item_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    placeholder_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    specification: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    hs_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )


    ordered_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False
    )


    allocated_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        default=0,
        server_default=text("0"),
        nullable=False
    )

    unit_of_measurement: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )


    price_basis: Mapped[str] = mapped_column(
        String(20),
        default="quantity",
        server_default="quantity",
        nullable=False
    )


    unit_price: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 4),
        nullable=True
    )

    
    weight_unit_price: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 4),
        nullable=True
    )


    unit_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )


    branch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("branches.id", ondelete="SET NULL"),
        nullable=True
    )

    requisition_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    required_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    requisition_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )

    reference_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    job_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    mo_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    description: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
        index=True
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    batch_group: Mapped["ConsignmentBatchGroup"] = relationship(
        back_populates="order_items"
    )

    item: Mapped[Optional["Item"]] = relationship(
        back_populates="consignment_order_items"
    )

    branch: Mapped[Optional["Branch"]] = relationship()

    lines: Mapped[list["ConsignmentItem"]] = relationship(
        back_populates="order_item"
    )


class Consignment(Base, TimestampMixin):
    __tablename__ = "consignments"

    __table_args__ = (


        Index(
            "uq_consignments_group_sequence",
            "batch_group_id", "batch_sequence",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)


    batch_group_id: Mapped[int] = mapped_column(
        ForeignKey("consignment_batch_groups.id", ondelete="RESTRICT",
                   deferrable=True, initially="DEFERRED"),
        nullable=False
    )


    batch_sequence: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default=text("1"),
        nullable=False
    )


    clearing_agent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clearing_agents.id", ondelete="SET NULL"),
        nullable=True
    )

    po_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    mode_of_shipment: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )

    cargo_readiness_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    etd: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    eta: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    eta_works: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    opening_or_retirement_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    foreign_total: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 4),
        nullable=True
    )

    pkr_total: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(20, 2),
        nullable=True
    )

    
    current_status: Mapped[str] = mapped_column(
        String(50),
        default="TT/LC in Process",
        nullable=False,
        index=True
    )

    effective_date: Mapped[date] = mapped_column(
        Date,
        nullable=True,
        index=True
    )
    
    remarks: Mapped[Optional[str]] = mapped_column(
        String(2000),
        nullable=True
    )

    
    gd_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    gd_filing_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    free_days_allowed: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )

    gate_out_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    demurrage_or_detention_paid: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    
    container_detention: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    
    loading_port_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ports.id", ondelete="SET NULL"),
        nullable=True
    )

    delivery_port_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ports.id", ondelete="SET NULL"),
        nullable=True
    )


    sent_to_logistics_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True
    )

    sent_to_trucking_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True
    )


    record_state: Mapped[str] = mapped_column(
        String(20),
        default="draft",
        server_default="draft",
        nullable=False,
        index=True
    )


    is_locked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
        index=True
    )


    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    deleted_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )


    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False
    )

    
    created_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[created_by_id]
    )

    deleted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[deleted_by_id]
    )

    eta_revisions: Mapped[list["EtaRevisionHistory"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )

    status_updates: Mapped[list["StatusUpdateHistory"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )

    change_history: Mapped[list["ConsignmentChangeHistory"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )

    clearing_agent: Mapped[Optional["ClearingAgent"]] = relationship(
        back_populates="consignments"
    )

    
    loading_port: Mapped[Optional["Port"]] = relationship(
        foreign_keys=[loading_port_id],
        back_populates="consignments_loading"
    )

    delivery_port: Mapped[Optional["Port"]] = relationship(
        foreign_keys=[delivery_port_id],
        back_populates="consignments_delivery"
    )


    items: Mapped[list["ConsignmentItem"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )


    batch_group: Mapped["ConsignmentBatchGroup"] = relationship(
        back_populates="batches",
        foreign_keys=[batch_group_id]
    )


class ConsignmentItem(Base, TimestampMixin):
    __tablename__ = "consignment_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("consignments.id", ondelete="CASCADE"),
        nullable=False
    )


    order_item_id: Mapped[int] = mapped_column(
        ForeignKey("consignment_order_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )


    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )


    eta_works: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)

    batch_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    net_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )

    gross_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )

    
    length: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )

    width: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )

    height: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )


    elc: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    alc: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    elc_updated_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    elc_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    alc_updated_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    alc_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    variance_absolute: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    variance_percentage: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(9, 2),
        nullable=True
    )


    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    consignment: Mapped["Consignment"] = relationship(
        back_populates="items"
    )


    order_item: Mapped["ConsignmentOrderItem"] = relationship(
        back_populates="lines"
    )


    elc_updated_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[elc_updated_by_id]
    )

    alc_updated_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[alc_updated_by_id]
    )


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)

    
    batch_group_id: Mapped[int] = mapped_column(
        ForeignKey("consignment_batch_groups.id"),
        nullable=False,
        index=True,
    )


    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("consignments.id", ondelete="CASCADE"),
        nullable=False
    )

    retirement_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    value: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 4),
        nullable=True
    )

    payment_exchange_rate: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 6),
        nullable=True
    )

    bank_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="Unpaid",
        nullable=False
    )

    bank_reference: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    batch_group: Mapped["ConsignmentBatchGroup"] = relationship(
        back_populates="payments",
        foreign_keys=[batch_group_id],
    )


class PaymentAddendum(Base, TimestampMixin):
    __tablename__ = "payment_addenda"

    id: Mapped[int] = mapped_column(primary_key=True)

    batch_group_id: Mapped[int] = mapped_column(
        ForeignKey("consignment_batch_groups.id"),
        nullable=False,
        index=True,
    )

    addendum_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    reference: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    value: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 4),
        nullable=True
    )

    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )


    bank_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    batch_group: Mapped["ConsignmentBatchGroup"] = relationship(
        back_populates="addenda",
    )


class EtaRevisionHistory(Base, TimestampMixin):
    __tablename__ = "eta_revision_history"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("consignments.id", ondelete="CASCADE"),
        nullable=False
    )

    
    eta_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    previous_eta: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    new_eta: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    cause_of_revision: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    consignment: Mapped["Consignment"] = relationship(
        back_populates="eta_revisions"
    )

    user: Mapped[Optional["User"]] = relationship()


class StatusUpdateHistory(Base, TimestampMixin):
    __tablename__ = "status_update_history"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("consignments.id", ondelete="CASCADE"),
        nullable=False
    )

    previous_status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )

    new_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    effective_date: Mapped[date] = mapped_column(
        Date,
        nullable=True,
        index=True
    )

    remarks: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    consignment: Mapped["Consignment"] = relationship(
        back_populates="status_updates"
    )

    user: Mapped[Optional["User"]] = relationship()


class ConsignmentChangeHistory(Base, TimestampMixin):
    __tablename__ = "consignment_change_history"
    __table_args__ = (
        Index("ix_change_history_consignment", "consignment_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("consignments.id", ondelete="CASCADE"),
        nullable=False
    )

    change_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    history: Mapped[dict] = mapped_column(
        JSON,
        default=dict,
        nullable=False
    )

    changed_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    
    is_reverted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    reverted_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    reverted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    is_revert: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    consignment: Mapped["Consignment"] = relationship(
        back_populates="change_history"
    )

    changed_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[changed_by_id]
    )

    reverted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[reverted_by_id]
    )
