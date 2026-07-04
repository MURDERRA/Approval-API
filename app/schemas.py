from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.validators import (
    validate_description,
    validate_identifier,
    validate_reason,
    validate_title,
)


class SourceType(str, Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class RequestStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class ApprovalRequestCreate(BaseModel):
    """Схема для создания заявки на согласование.

    Attributes:
        source_type: тип источника (publication, scenario, edit, external).
        source_id: идентификатор источника.
        title: заголовок заявки.
        description: описание заявки (опционально).
        reviewer_user_ids: список идентификаторов ревьюеров.
    """

    model_config = ConfigDict(populate_by_name=True)

    source_type: SourceType = Field(
        alias="sourceType",
        description="Тип источника: publication, scenario, edit или external",
    )
    source_id: str = Field(
        alias="sourceId",
        min_length=1,
        max_length=256,
        description="Идентификатор источника",
    )
    title: str = Field(
        min_length=1,
        max_length=512,
        description="Заголовок заявки",
    )
    description: str | None = Field(
        default=None,
        max_length=4000,
        description="Описание заявки",
    )
    reviewer_user_ids: list[str] = Field(
        alias="reviewerUserIds",
        min_length=1,
        max_length=50,
        description="Список идентификаторов ревьюеров",
    )

    @field_validator("source_id")
    @classmethod
    def validate_source_id(cls, v: str) -> str:
        """Валидация source_id с кастомным валидатором."""
        return validate_identifier(v)

    @field_validator("title")
    @classmethod
    def validate_title_field(cls, v: str) -> str:
        """Валидация title с кастомным валидатором."""
        return validate_title(v)

    @field_validator("description")
    @classmethod
    def validate_description_field(cls, v: str | None) -> str | None:
        """Валидация description с кастомным валидатором."""
        return validate_description(v)

    @field_validator("reviewer_user_ids")
    @classmethod
    def unique_reviewers(cls, v: list[str]) -> list[str]:
        """Проверяет уникальность и корректность идентификаторов ревьюеров."""
        if len(set(v)) != len(v):
            raise ValueError("reviewerUserIds must not contain duplicates")
        if any(not uid.strip() for uid in v):
            raise ValueError("reviewerUserIds must not contain empty values")
        for uid in v:
            validate_identifier(uid)
        return v


class ApproveDecision(BaseModel):
    """Схема для одобрения заявки.

    Attributes:
        comment: комментарий к одобрению (опционально).
    """

    comment: str | None = Field(
        default=None,
        max_length=2000,
        description="Комментарий к одобрению",
    )

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, v: str | None) -> str | None:
        """Валидация комментария."""
        if v is None:
            return None
        return validate_reason(v)


class RejectDecision(BaseModel):
    """Схема для отклонения заявки.

    Attributes:
        reason: причина отклонения (обязательно).
    """

    reason: str = Field(
        min_length=1,
        max_length=2000,
        description="Причина отклонения",
    )

    @field_validator("reason")
    @classmethod
    def validate_reason_field(cls, v: str) -> str:
        """Валидация причины отклонения."""
        return validate_reason(v)


class CancelDecision(BaseModel):
    """Схема для отмены заявки.

    Attributes:
        reason: причина отмены (обязательно).
    """

    reason: str = Field(
        min_length=1,
        max_length=2000,
        description="Причина отмены",
    )

    @field_validator("reason")
    @classmethod
    def validate_reason_field(cls, v: str) -> str:
        """Валидация причины отмены."""
        return validate_reason(v)


class ApprovalRequestOut(BaseModel):
    """Схема для вывода заявки.

    Attributes:
        id: идентификатор заявки.
        workspace_id: идентификатор workspace.
        source_type: тип источника.
        source_id: идентификатор источника.
        title: заголовок заявки.
        description: описание заявки.
        status: статус заявки.
        reviewer_user_ids: список идентификаторов ревьюеров.
        created_by: автор заявки.
        resolved_by: пользователь, разрешивший заявку.
        resolved_at: дата разрешения.
        resolution_note: комментарий к разрешению.
        created_at: дата создания.
        updated_at: дата обновления.
    """

    model_config = ConfigDict(populate_by_name=True)

    id: str
    workspace_id: str = Field(serialization_alias="workspaceId")
    source_type: SourceType = Field(serialization_alias="sourceType")
    source_id: str = Field(serialization_alias="sourceId")
    title: str
    description: str | None = None
    status: RequestStatus
    reviewer_user_ids: list[str] = Field(serialization_alias="reviewerUserIds")
    created_by: str = Field(serialization_alias="createdBy")
    resolved_by: str | None = Field(default=None, serialization_alias="resolvedBy")
    resolved_at: datetime | None = Field(default=None, serialization_alias="resolvedAt")
    resolution_note: str | None = Field(default=None, serialization_alias="resolutionNote")
    created_at: datetime = Field(serialization_alias="createdAt")
    updated_at: datetime = Field(serialization_alias="updatedAt")


class ApprovalRequestList(BaseModel):
    """Схема для списка заявок с пагинацией.

    Attributes:
        items: список заявок.
        total: общее количество заявок.
        limit: размер страницы.
        offset: смещение.
    """

    items: list[ApprovalRequestOut]
    total: int
    limit: int
    offset: int
