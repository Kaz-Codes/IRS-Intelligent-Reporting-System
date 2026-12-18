from typing import Optional, TYPE_CHECKING

from app.database import Base
from app.models_mixins import TimestampMixin

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship


if TYPE_CHECKING:
    from app.accounts.models import User


class ActivityLog(Base, TimestampMixin):
    __tablename__ = "activity_logs"

    id : Mapped[int] = mapped_column(primary_key = True)

    user_id : Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete = "SET NULL"),
        nullable = True,
        index = True
    )

    
    username : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )


    action : Mapped[str] = mapped_column(
        String(50),
        nullable = False
    )

    method : Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable = True
    )

    path : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )


    entity_type : Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable = True
    )

    entity_id : Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable = True
    )

    status_code : Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable = True
    )

    detail : Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable = True
    )

    user : Mapped[Optional["User"]] = relationship()
