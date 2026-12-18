from datetime import date, datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING

from app.database import Base
from app.enums import JobKind, PackingStatus
from app.models_mixins import TimestampMixin

from sqlalchemy import (
    JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String,
    UniqueConstraint, text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship


if TYPE_CHECKING:
    from app.accounts.models import User
    from app.masters.models import Customer


class LogisticsOrderGroup(Base, TimestampMixin):
    __tablename__ = "logistics_order_groups"

    id: Mapped[int] = mapped_column(primary_key=True)


    order_type: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )

    
    department: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )


    job_kind: Mapped[str] = mapped_column(
        String(20),
        default=JobKind.STANDARD.value,
        server_default=JobKind.STANDARD.value,
        nullable=False,
        index=True
    )


    shipment_mode: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        index=True
    )


    origin_country: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    origin_city: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    origin_province: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    mill: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )


    total_packages: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )


    packing_progress: Mapped[str] = mapped_column(
        String(20),
        default="Not started",
        server_default=text("'Not started'"),
        nullable=False,
        index=True,
    )

    unallocated_items: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False
    )

    unallocated_jobs: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False
    )

    packing_outstanding: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )


    customer_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    customer: Mapped[Optional["Customer"]] = relationship()


    mo_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True
    )

    incoterm: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True
    )

    customer_note: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True
    )

    
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False
    )

    created_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[created_by_id]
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

    deleted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[deleted_by_id]
    )

    jobs: Mapped[list["LogisticsJob"]] = relationship(
        back_populates="order_group",
        cascade="all, delete-orphan",
        order_by="LogisticsJob.id"
    )

    batches: Mapped[list["LogisticsConsignment"]] = relationship(
        back_populates="order_group",
        order_by="LogisticsConsignment.batch_no"
    )


class LogisticsConsignment(Base, TimestampMixin):
    __tablename__ = "logistics_consignments"

    id: Mapped[int] = mapped_column(primary_key=True)


    order_group_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_order_groups.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    order_group: Mapped["LogisticsOrderGroup"] = relationship(
        back_populates="batches"
    )


    batch_no: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1")
    )

    batch_label: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    pol: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    pod: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    shipping_line: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    clearing_agent: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    booking_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    port_in_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    etd_sailing_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    cro_arrival_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    actual_arrival_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    hub_arrival_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    hub_stayed_days: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )

    cc_docs_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    shipping_agent: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )


    quoted_sea_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    cut_off_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    stuffing_location: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )


    pickup_from: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    vessel_voyage: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )


    actual_rfd_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    first_rfd_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    rfd_history: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )


    colour_code: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    packing_works: Mapped[Optional[list[str]]] = mapped_column(
        ARRAY(String(255)),
        nullable=True
    )

    target_packing_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    packing_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    target_packing_material_mfg_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    actual_packing_material_mfg_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    quoted_packing_cost: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    packing_status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        server_default=PackingStatus.PACKING_UNDER_MANUFACTURING.value,
    )


    on_shipping_plan: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )


    bank_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    payment_term: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    doc_drafts_customer: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_gen3: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_gen4: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_gen5: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_fumigation_certificate: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_certificate_of_origin: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_dhl_courier: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_insurance: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )

    doc_handed_over_to_reviewer: Mapped[str] = mapped_column(
        String(20),
        default="Pending",
        server_default=text("'Pending'"),
        nullable=False
    )


    packing_cost: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    transportation_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    
    container_detention: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    insurance: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    trucking_lhr_to_khi: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    fumigation_cost: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    lashing: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    hub_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    hub_container_movement: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    custom_clearance_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    port_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    dhl_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    sea_air_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    fob_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    lolo_yard_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    dump_at_yard: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    dumping_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    weighment_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    loading_unloading_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    port_return_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    port_storage_charges: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    
    current_status: Mapped[str] = mapped_column(
        String(50),
        default="Under Production",
        nullable=False,
        index=True
    )


    effective_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        index=True
    )


    gate_out_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    sent_to_trucking: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )


    sent_to_trucking_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True
    )


    remarks_log: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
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


    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False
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

    
    created_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[created_by_id]
    )

    deleted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[deleted_by_id]
    )


    packages: Mapped[list["LogisticsPackage"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan",
        order_by="LogisticsPackage.id"
    )

    containers: Mapped[list["LogisticsContainer"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan",
        order_by="LogisticsContainer.id"
    )

    status_updates: Mapped[list["LogisticsStatusHistory"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )

    change_history: Mapped[list["LogisticsChangeHistory"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )


class LogisticsJob(Base, TimestampMixin):
    __tablename__ = "logistics_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)


    order_group_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_order_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    
    job_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True
    )


    component_detail: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    
    quantity: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )

    
    net_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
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

    order_group: Mapped["LogisticsOrderGroup"] = relationship(
        back_populates="jobs"
    )


    job_items: Mapped[list["LogisticsJobItem"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="LogisticsJobItem.id"
    )


class LogisticsJobItem(Base, TimestampMixin):
    __tablename__ = "logistics_job_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    job_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    item_name: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )

    quantity: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )

    net_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )

    
    unit_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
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

    job: Mapped["LogisticsJob"] = relationship(
        back_populates="job_items"
    )


class LogisticsPackage(Base, TimestampMixin):
    __tablename__ = "logistics_packages"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_consignments.id", ondelete="CASCADE"),
        nullable=False
    )


    container_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("logistics_containers.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )


    box_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )


    box_length: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )

    box_width: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )

    box_height: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True
    )


    box_net_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )


    box_gross_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )


    package_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=True
    )


    package_no: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )

    allocations: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )


    line_packing_status: Mapped[Optional[str]] = mapped_column(
        String(50),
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

    consignment: Mapped["LogisticsConsignment"] = relationship(
        back_populates="packages"
    )


    container: Mapped[Optional["LogisticsContainer"]] = relationship()


class LogisticsContainer(Base, TimestampMixin):
    __tablename__ = "logistics_containers"
    __table_args__ = (
        UniqueConstraint("container_no", "container_type", name="uq_logistics_containers_no_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_consignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    container_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True
    )

    container_type: Mapped[Optional[str]] = mapped_column(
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

    consignment: Mapped["LogisticsConsignment"] = relationship(
        back_populates="containers"
    )


class LogisticsStatusHistory(Base, TimestampMixin):
    __tablename__ = "logistics_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_consignments.id", ondelete="CASCADE"),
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
        nullable=False,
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

    consignment: Mapped["LogisticsConsignment"] = relationship(
        back_populates="status_updates"
    )

    user: Mapped[Optional["User"]] = relationship()


class LogisticsChangeHistory(Base, TimestampMixin):
    __tablename__ = "logistics_change_history"
    __table_args__ = (
        Index("ix_logistics_change_history_consignment", "consignment_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("logistics_consignments.id", ondelete="CASCADE"),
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

    consignment: Mapped["LogisticsConsignment"] = relationship(
        back_populates="change_history"
    )

    changed_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[changed_by_id]
    )

    reverted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[reverted_by_id]
    )
