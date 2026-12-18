from datetime import datetime
from typing import Optional, TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models_mixins import TimestampMixin

if TYPE_CHECKING:
    from app.accounts.models import User


class SavedReport(Base, TimestampMixin):
    __tablename__ = "saved_reports"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )


    types: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list
    )

    
    columns: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list
    )


    filters: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict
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
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    created_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[created_by_id]
    )

    deleted_by: Mapped[Optional["User"]] = relationship(
        foreign_keys=[deleted_by_id]
    )
