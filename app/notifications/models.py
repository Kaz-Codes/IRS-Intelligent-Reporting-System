from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON, DateTime, ForeignKey, Index, Integer, String, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import NotificationChannel, NotificationDeliveryStatus
from app.models_mixins import TimestampMixin


class NotificationEvent(Base, TimestampMixin):
    __tablename__ = "notification_events"
    __table_args__ = (
        
        
        Index("ix_notification_events_created_at", "created_at"),


        Index(
            "uq_notification_events_dedupe_key",
            "dedupe_key",
            unique=True,
            postgresql_where=text("dedupe_key IS NOT NULL"),
        ),


        Index(
            "ix_notification_events_fanout_queue",
            "id",
            postgresql_where=text("fanned_out_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )


    severity: Mapped[str] = mapped_column(String(20), nullable=False)

    tier: Mapped[str] = mapped_column(String(20), nullable=False)

    module: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    
    title: Mapped[str] = mapped_column(String(255), nullable=False)

    body: Mapped[str] = mapped_column(String(2000), nullable=False)


    entity_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


    branch: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True
    )


    payload: Mapped[dict] = mapped_column(
        JSON,
        default=dict,
        nullable=False
    )


    dedupe_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


    fanned_out_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    deliveries: Mapped[list["NotificationDelivery"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan"
    )


class NotificationDelivery(Base, TimestampMixin):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        
        
        Index(
            "ix_notification_deliveries_user_read_created",
            "user_id", "read_at", "created_at",
        ),
        
        
        Index("ix_notification_deliveries_created_at", "created_at"),


        Index("ix_notification_deliveries_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


    event_id: Mapped[int] = mapped_column(
        ForeignKey("notification_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    channel: Mapped[str] = mapped_column(
        String(20),
        default=NotificationChannel.IN_APP.value,
        server_default=NotificationChannel.IN_APP.value,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default=NotificationDeliveryStatus.PENDING.value,
        server_default=NotificationDeliveryStatus.PENDING.value,
        nullable=False
    )


    external_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


    read_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )


    group_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    event: Mapped["NotificationEvent"] = relationship(back_populates="deliveries")


class NotificationState(Base, TimestampMixin):
    __tablename__ = "notification_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    state_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )


    state_value: Mapped[str] = mapped_column(String(50), nullable=False)

    last_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )


    last_event_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("notification_events.id", ondelete="SET NULL"),
        nullable=True
    )
