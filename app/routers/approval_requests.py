"""HTTP-эндпоинты для работы с заявками на согласование.

Обеспечивает:
- Создание заявок
- Получение списка заявок с пагинацией и фильтрацией
- Получение отдельной заявки
- Одобрение/отклонение/отмена заявок
- Идемпотентность через Idempotency-Key
"""

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app import idempotency
from app.auth import Principal, get_principal
from app.config import config
from app.database import get_db
from app.logger import logger
from app.schemas import (
    ApprovalRequestCreate,
    ApprovalRequestList,
    ApprovalRequestOut,
    ApproveDecision,
    CancelDecision,
    RejectDecision,
)
from app.serializers import to_out
from app.services.approval_service import get_approval_service

limiter = Limiter(key_func=get_remote_address)

router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/approval-requests",
    tags=["approval-requests"],
)


@router.post("", response_model=ApprovalRequestOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("100/minute")
def create_approval_request(request: Request,
    workspace_id: str,
    payload: ApprovalRequestCreate,
    response: Response,
    principal: Principal = Depends(get_principal),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> ApprovalRequestOut:
    """Создаёт новую заявку на согласование.

    Требует действия: approval:create
    """
    principal.require("approval:create")
    service = get_approval_service(db)

    logger.info(
        "create_request_start",
        extra={
            "workspace_id": workspace_id,
            "user_id": principal.user_id,
            "source_type": payload.source_type.value,
            "source_id": payload.source_id,
        },
    )

    def _create() -> dict:
        req = service.create_request(
            workspace_id, principal.user_id, payload)
        return to_out(req).model_dump(mode="json")

    body, status_code = idempotency.run_idempotent(
        db,
        principal.workspace_id,
        "create_approval_request",
        idempotency_key,
        payload.model_dump(mode="json", by_alias=True),
        status.HTTP_201_CREATED,
        _create,
    )
    response.status_code = status_code
    logger.info("create_request_complete", extra={"request_id": body["id"]})
    return body


@router.get("", response_model=ApprovalRequestList)
@limiter.limit("100/minute")
def list_approval_requests(request: Request,
    workspace_id: str,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int | None = Query(default=None, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> ApprovalRequestList:
    """Возвращает список заявок с пагинацией и фильтрацией по статусу.

    Требует действия: approval:read
    """
    principal.require("approval:read")
    service = get_approval_service(db)

    page_limit = min(limit or config.page_size_default, config.page_size_max)
    items, total = service.list_requests(
        principal.workspace_id, status_filter, page_limit, offset)

    logger.info(
        "list_requests",
        extra={
            "workspace_id": workspace_id,
            "total": total,
            "limit": page_limit,
            "offset": offset,
        },
    )
    return ApprovalRequestList(
        items=[to_out(i) for i in items],
        total=total,
        limit=page_limit,
        offset=offset,
    )


@router.get("/{request_id}", response_model=ApprovalRequestOut)
@limiter.limit("100/minute")
def get_approval_request(request: Request,
    workspace_id: str,
    request_id: str,
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> ApprovalRequestOut:
    """Возвращает данные конкретной заявки.

    Требует действия: approval:read
    """
    principal.require("approval:read")
    service = get_approval_service(db)

    logger.info(
        "get_request",
        extra={"workspace_id": workspace_id, "request_id": request_id},
    )
    req = service.get_request(principal.workspace_id, request_id)
    return to_out(req)


@router.post("/{request_id}/approve", response_model=ApprovalRequestOut)
@limiter.limit("100/minute")
def approve_approval_request(request: Request,
    workspace_id: str,
    request_id: str,
    payload: ApproveDecision,
    response: Response,
    principal: Principal = Depends(get_principal),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> ApprovalRequestOut:
    """Одобряет заявку.

    Требует действия: approval:decide
    """
    principal.require("approval:decide")
    service = get_approval_service(db)

    logger.info(
        "approve_request_start",
        extra={
            "workspace_id": workspace_id,
            "request_id": request_id,
            "user_id": principal.user_id,
        },
    )

    def _approve() -> dict:
        req = service.approve_request(
            principal.workspace_id, request_id, principal.user_id, payload.comment)
        return to_out(req).model_dump(mode="json")

    body, status_code = idempotency.run_idempotent(
        db,
        principal.workspace_id,
        f"approve:{request_id}",
        idempotency_key,
        payload.model_dump(mode="json"),
        status.HTTP_200_OK,
        _approve,
    )
    response.status_code = status_code
    logger.info(
        "approve_request_complete",
        extra={"workspace_id": workspace_id, "request_id": request_id},
    )
    return body


@router.post("/{request_id}/reject", response_model=ApprovalRequestOut)
@limiter.limit("100/minute")
def reject_approval_request(request: Request,
    workspace_id: str,
    request_id: str,
    payload: RejectDecision,
    response: Response,
    principal: Principal = Depends(get_principal),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> ApprovalRequestOut:
    """Отклоняет заявку.

    Требует действия: approval:decide
    """
    principal.require("approval:decide")
    service = get_approval_service(db)

    logger.info(
        "reject_request_start",
        extra={
            "workspace_id": workspace_id,
            "request_id": request_id,
            "user_id": principal.user_id,
        },
    )

    def _reject() -> dict:
        req = service.reject_request(
            principal.workspace_id, request_id, principal.user_id, payload.reason)
        return to_out(req).model_dump(mode="json")

    body, status_code = idempotency.run_idempotent(
        db,
        principal.workspace_id,
        f"reject:{request_id}",
        idempotency_key,
        payload.model_dump(mode="json"),
        status.HTTP_200_OK,
        _reject,
    )
    response.status_code = status_code
    logger.info(
        "reject_request_complete",
        extra={"workspace_id": workspace_id, "request_id": request_id},
    )
    return body


@router.post("/{request_id}/cancel", response_model=ApprovalRequestOut)
@limiter.limit("100/minute")
def cancel_approval_request(request: Request,
    workspace_id: str,
    request_id: str,
    payload: CancelDecision,
    response: Response,
    principal: Principal = Depends(get_principal),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> ApprovalRequestOut:
    """Отменяет заявку.

    Требует действия: approval:cancel
    """
    principal.require("approval:cancel")
    service = get_approval_service(db)

    logger.info(
        "cancel_request_start",
        extra={
            "workspace_id": workspace_id,
            "request_id": request_id,
            "user_id": principal.user_id,
        },
    )

    def _cancel() -> dict:
        req = service.cancel_request(
            principal.workspace_id, request_id, principal.user_id, payload.reason)
        return to_out(req).model_dump(mode="json")

    body, status_code = idempotency.run_idempotent(
        db,
        principal.workspace_id,
        f"cancel:{request_id}",
        idempotency_key,
        payload.model_dump(mode="json"),
        status.HTTP_200_OK,
        _cancel,
    )
    response.status_code = status_code
    logger.info(
        "cancel_request_complete",
        extra={"workspace_id": workspace_id, "request_id": request_id},
    )
    return body
