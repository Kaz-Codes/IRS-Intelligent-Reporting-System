from typing import Optional, TYPE_CHECKING

from app.database import Base
from app.models_mixins import TimestampMixin

from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.loading.schemas.stores_schemas import Stock, Issuance, PurchasesData, StoreRequisition


if TYPE_CHECKING:
    from app.imports.models import Consignment, ConsignmentItem
    from app.logistics.models import LogisticsOrderGroup
    from app.trucking.models import TruckingConsignment


class Supplier(Base, TimestampMixin):
    __tablename__ = "suppliers"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        unique = True,
        nullable = False
    )

    country : Mapped[str] = mapped_column(
        String(255),
        nullable = True
    )

    city : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    contact_name : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    phone : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )

    email : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    
    default_currency : Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable = True
    )

    default_payment_terms : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )


    consignment_groups : Mapped[list["ConsignmentBatchGroup"]] = relationship(
        back_populates = "supplier"
    )


class Branch(Base, TimestampMixin):
    __tablename__ = "branches"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        unique = True,
        nullable = False
    )

    code : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )

    city : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    address : Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )


    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )


    consignment_groups : Mapped[list["ConsignmentBatchGroup"]] = relationship(
        back_populates = "works_branch"
    )


class Works(Base, TimestampMixin):
    __tablename__ = "works"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        unique = True,
        nullable = False
    )

    code : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )

    ntn_strn : Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable = True
    )

    note : Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        unique = True,
        nullable = False
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        server_default = text("true"),
        nullable = False
    )


    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        server_default = text("true"),
        nullable = False
    )


    logistics_order_groups : Mapped[list["LogisticsOrderGroup"]] = relationship(
        back_populates = "customer"
    )


class Port(Base, TimestampMixin):
    __tablename__ = "ports"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        nullable = False
    )

    country : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    port_type : Mapped[str] = mapped_column(
        String(20),
        default = "Sea",
        nullable = False
    )

    un_locode : Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable = True
    )

    used_as : Mapped[Optional[str]] = mapped_column(
        String(20),
        default = "Both",
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )


    consignments_loading : Mapped[list["Consignment"]] = relationship(
        foreign_keys = "Consignment.loading_port_id",
        back_populates = "loading_port"
    )

    consignments_delivery : Mapped[list["Consignment"]] = relationship(
        foreign_keys = "Consignment.delivery_port_id",
        back_populates = "delivery_port"
    )

    clearing_agents : Mapped[list["ClearingAgent"]] = relationship(
        back_populates = "primary_port"
    )


class ClearingAgent(Base, TimestampMixin):
    __tablename__ = "clearing_agents"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        unique = True,
        nullable = False
    )

    licence_no : Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable = True
    )

    contact_name : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    phone : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )

    primary_port_id : Mapped[Optional[int]] = mapped_column(
        ForeignKey("ports.id", ondelete = "SET NULL"),
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    primary_port : Mapped[Optional["Port"]] = relationship(
        back_populates = "clearing_agents"
    )

    consignments : Mapped[list["Consignment"]] = relationship(
        back_populates = "clearing_agent"
    )


class Transporter(Base, TimestampMixin):
    __tablename__ = "transporters"

    id : Mapped[int] = mapped_column(primary_key = True)

    name : Mapped[str] = mapped_column(
        String(255),
        unique = True,
        nullable = False
    )

    contact_name : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    phone : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )

    ntn : Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        server_default = text("true"),
        nullable = False
    )


    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        server_default = text("true"),
        nullable = False
    )

    trucking_jobs : Mapped[list["TruckingConsignment"]] = relationship(
        back_populates = "transporter"
    )


class Item(Base, TimestampMixin):
    __tablename__ = "items"

    id : Mapped[int] = mapped_column(primary_key = True)

    item_code : Mapped[str] = mapped_column(
        String(100),
        unique = True,
        nullable = False
    )

    name : Mapped[str] = mapped_column(
        String(255),
        nullable = True
    )

    default_specification : Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable = True
    )

    default_unit_of_measurement : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )


    category : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    is_verified : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    hs_codes : Mapped[list["HsCode"]] = relationship(
        back_populates = "item",
        cascade = "all, delete-orphan"
    )


    consignment_order_items : Mapped[list["ConsignmentOrderItem"]] = relationship(
        back_populates = "item"
    )

    stock: Mapped[list["Stock"]] = relationship(
    back_populates="item"
    )

    issuances: Mapped[list["Issuance"]] = relationship(
        back_populates="item"
    )
    
    store_requisitions: Mapped[list["StoreRequisition"]] = relationship(
        back_populates="item"
    )
    
    purchases: Mapped[list["PurchasesData"]] = relationship(
        back_populates="item"
    )


class HsCode(Base, TimestampMixin):
    __tablename__ = "hs_codes"
    __table_args__ = (
        UniqueConstraint("item_id", "code", name = "unique_hs_code_per_item"),
    )

    id : Mapped[int] = mapped_column(primary_key = True)

    item_id : Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete = "CASCADE"),
        nullable = False
    )

    code : Mapped[str] = mapped_column(
        String(50),
        nullable = False
    )


    is_active : Mapped[bool] = mapped_column(
        Boolean,
        default = True,
        nullable = False
    )

    item : Mapped["Item"] = relationship(
        back_populates = "hs_codes"
    )
