from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TransporterLedger(Base):
    __tablename__ = "transporter_ledger"

    id: Mapped[int] = mapped_column(primary_key=True)

    
    transporter_name: Mapped[Optional[str]] = mapped_column(String(255), index=True)


    transporter_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True, index=True)

    
    transporter_type: Mapped[Optional[str]] = mapped_column(String(50))

    sender: Mapped[Optional[str]] = mapped_column(String(255))
    receiver: Mapped[Optional[str]] = mapped_column(String(255))
    requester: Mapped[Optional[str]] = mapped_column(String(255))
    item_name: Mapped[Optional[str]] = mapped_column(String(500))


    vehicle_number: Mapped[Optional[str]] = mapped_column(String(255))


    freight: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))


    payment_by: Mapped[Optional[str]] = mapped_column(String(50))

    
    invoice_no: Mapped[Optional[str]] = mapped_column(String(100), index=True)

    
    bill_generation_date: Mapped[Optional[date]] = mapped_column(Date)
    execution_date: Mapped[Optional[date]] = mapped_column(Date)
    bill_submission: Mapped[Optional[date]] = mapped_column(Date, index=True)
    payment_date: Mapped[Optional[date]] = mapped_column(Date)


    payment_status: Mapped[Optional[str]] = mapped_column(String(30), index=True)
