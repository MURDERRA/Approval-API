import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (JSON, DateTime, Enum, ForeignKey, Integer, String,
                        Text, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class SourceType(str, enum.Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class RequestStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[str] = mapped_column(String(36),
                                    primary_key=True,
                                    default=_uuid)
    workspace_id: Mapped[str] = mapped_column(String(128),
                                              index=True,
                                              nullable=False)
    source_type: Mapped[str] = mapped_column(Enum(SourceType,
                                                  native_enum=False,
                                                  length=32),
                                             nullable=False)
    source_id: Mapped[str] = mapped_column(String(256), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(RequestStatus, native_enum=False, length=32),
        nullable=False,
        default=RequestStatus.pending.value,
        index=True,
    )
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    resolved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=_now,
                                                 onupdate=_now)

    reviewers: Mapped[list["ApprovalReviewer"]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        lazy="selectin")
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="request", cascade="all, delete-orphan")


class ApprovalReviewer(Base):
    __tablename__ = "approval_reviewers"
    __table_args__ = (UniqueConstraint("request_id",
                                       "user_id",
                                       name="uq_request_reviewer"), )

    id: Mapped[str] = mapped_column(String(36),
                                    primary_key=True,
                                    default=_uuid)
    request_id: Mapped[str] = mapped_column(ForeignKey("approval_requests.id"),
                                            nullable=False,
                                            index=True)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False)

    request: Mapped["ApprovalRequest"] = relationship(
        back_populates="reviewers")


class AuditLog(Base):
    """Неизменяемый журнал: кто и какое действие выполнил над заявкой"""

    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36),
                                    primary_key=True,
                                    default=_uuid)
    workspace_id: Mapped[str] = mapped_column(String(128),
                                              index=True,
                                              nullable=False)
    request_id: Mapped[str] = mapped_column(ForeignKey("approval_requests.id"),
                                            nullable=False,
                                            index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=_now)

    request: Mapped["ApprovalRequest"] = relationship(
        back_populates="audit_logs")


class IdempotencyRecord(Base):
    """Хранит ответ на POST-запрос, чтобы повтор с тем же Idempotency-Key не создавал дублей"""

    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("workspace_id",
                                       "endpoint",
                                       "key",
                                       name="uq_idempotency"), )

    id: Mapped[str] = mapped_column(String(36),
                                    primary_key=True,
                                    default=_uuid)
    workspace_id: Mapped[str] = mapped_column(String(128), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(160), nullable=False)
    key: Mapped[str] = mapped_column(String(256), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=_now)


class OutboxEvent(Base):
    """Исходящие события для будущей интеграции (публикация в шину сообщений)"""

    __tablename__ = "outbox_events"

    id: Mapped[str] = mapped_column(String(36),
                                    primary_key=True,
                                    default=_uuid)
    workspace_id: Mapped[str] = mapped_column(String(128),
                                              index=True,
                                              nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    published: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 default=_now)
