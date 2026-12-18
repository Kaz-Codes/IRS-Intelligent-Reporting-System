from datetime import date, datetime
from decimal import Decimal
from typing import Optional, TYPE_CHECKING

from app.database import Base
from app.models_mixins import TimestampMixin

from sqlalchemy import (
    JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship


if TYPE_CHECKING:
    from app.accounts.models import User
    from app.masters.models import Transporter


class TruckingConsignment(Base, TimestampMixin):
    __tablename__ = "trucking_consignments"
    __table_args__ = (


        Index("ix_trucking_consignments_source_ref", "source", "source_ref"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)


    movement_type: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )


    source: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True
    )


    source_ref: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    
    taken_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    taken_snapshot: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    execution_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    transporter_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )


    transporter_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("transporters.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    transporter: Mapped[Optional["Transporter"]] = relationship(
        back_populates="trucking_jobs"
    )

    shifting_type: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )

    item_details: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
    )


    items: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )


    pickups: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )

    destinations: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )


    pickup: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    destination: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )

    
    reference_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )


    quoted_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    actual_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    payment_term: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )

    
    detention: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    
    dispatch_note_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )

    eta_works: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True
    )


    transit_days: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )


    consignment_lines: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )


    bill_builty_status: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True
    )

    ledger_entry_status: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True
    )

    bill_clearance_status: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True
    )

    remarks: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True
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


    vehicles: Mapped[list["TruckingVehicle"]] = relationship(
        secondary="trucking_vehicle_jobs",
        primaryjoin=(
            "and_(TruckingConsignment.id == TruckingVehicleJob.consignment_id,"
            " TruckingVehicleJob.is_deleted == False)"
        ),
        secondaryjoin="TruckingVehicleJob.vehicle_id == TruckingVehicle.id",
        viewonly=True,
        order_by="TruckingVehicle.id",
    )

    
    vehicle_links: Mapped[list["TruckingVehicleJob"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )

    change_history: Mapped[list["TruckingChangeHistory"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan"
    )

    sources: Mapped[list["TruckingJobSource"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan",
        order_by="TruckingJobSource.id",
    )

    invoices: Mapped[list["TruckingInvoice"]] = relationship(
        back_populates="consignment",
        cascade="all, delete-orphan",
        order_by="TruckingInvoice.id",
    )


class TruckingVehicle(Base, TimestampMixin):
    __tablename__ = "trucking_vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_consignments.id", ondelete="CASCADE"),
        nullable=False
    )

    vehicle_number: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )

    vehicle_type: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    no_of_packages: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True
    )

    driver_phone: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )


    gross_weight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 3),
        nullable=True
    )


    containers: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )


    container_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )

    container_type: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True
    )


    quoted_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    actual_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )


    comparable_quoted_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    comparable_actual_freight: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True
    )

    tracking_status: Mapped[str] = mapped_column(
        String(20),
        default="Going to load",
        nullable=False
    )


    package_refs: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )


    import_consignment_refs: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )


    item_allocations: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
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


    consignment: Mapped["TruckingConsignment"] = relationship(
        foreign_keys=[consignment_id]
    )

    job_links: Mapped[list["TruckingVehicleJob"]] = relationship(
        back_populates="vehicle",
        cascade="all, delete-orphan"
    )


class TruckingVehicleJob(Base, TimestampMixin):
    __tablename__ = "trucking_vehicle_jobs"
    __table_args__ = (


        Index(
            "uq_trucking_vehicle_jobs_live",
            "vehicle_id", "consignment_id",
            unique=True,
            postgresql_where=text("is_deleted = false"),
        ),
        Index("ix_trucking_vehicle_jobs_consignment", "consignment_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_consignments.id", ondelete="CASCADE"),
        nullable=False
    )

    
    package_refs: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )

    
    import_consignment_refs: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
    )


    item_allocations: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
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

    vehicle: Mapped["TruckingVehicle"] = relationship(
        back_populates="job_links"
    )

    consignment: Mapped["TruckingConsignment"] = relationship(
        back_populates="vehicle_links"
    )


class TruckingJobSource(Base, TimestampMixin):
    __tablename__ = "trucking_job_sources"
    __table_args__ = (
        Index(
            "uq_trucking_job_sources_live",
            "consignment_id", "source", "source_ref",
            unique=True,
            postgresql_where=text("is_deleted = false"),
        ),
        Index("ix_trucking_job_sources_ref", "source", "source_ref"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_consignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    source: Mapped[str] = mapped_column(String(30), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(100), nullable=False)


    source_label: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    
    taken_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    taken_snapshot: Mapped[list] = mapped_column(
        JSON,
        default=list,
        server_default=text("'[]'"),
        nullable=False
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

    consignment: Mapped["TruckingConsignment"] = relationship(
        back_populates="sources"
    )


class TruckingInvoice(Base, TimestampMixin):


    __tablename__ = "trucking_invoices"

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_consignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


    invoice_no: Mapped[Optional[str]] = mapped_column(String(100), index=True)

    bill_generation_date: Mapped[Optional[date]] = mapped_column(Date)
    bill_submission: Mapped[Optional[date]] = mapped_column(Date, index=True)
    payment_date: Mapped[Optional[date]] = mapped_column(Date)


    payment_by: Mapped[Optional[str]] = mapped_column(String(50))


    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))


    payment_status: Mapped[Optional[str]] = mapped_column(String(30), index=True)

    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", index=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True)

    consignment: Mapped["TruckingConsignment"] = relationship(back_populates="invoices")
    vehicle_links: Mapped[list["TruckingInvoiceVehicle"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan")


class TruckingInvoiceVehicle(Base, TimestampMixin):


    __tablename__ = "trucking_invoice_vehicles"
    __table_args__ = (
        Index("uq_trucking_invoice_vehicles_live", "invoice_id", "vehicle_id",
              unique=True, postgresql_where=text("is_deleted = false")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_invoices.id", ondelete="CASCADE"),
        nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_vehicles.id", ondelete="CASCADE"),
        nullable=False, index=True)

    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", index=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True)

    invoice: Mapped["TruckingInvoice"] = relationship(back_populates="vehicle_links")


class TruckingChangeHistory(Base, TimestampMixin):
    __tablename__ = "trucking_change_history"
    __table_args__ = (
        Index("ix_trucking_change_history_consignment", "consignment_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    consignment_id: Mapped[int] = mapped_column(
        ForeignKey("trucking_consignments.id", ondelete="CASCADE"),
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

    consignment: Mapped["TruckingConsignment"] = relationship(
        back_populates="change_history"
    )

    changed_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[changed_by_id]
    )

    reverted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[reverted_by_id]
    )
