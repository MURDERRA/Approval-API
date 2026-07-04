"""Слой репозитория: прямой доступ к данным (ORM-запросы).

Изолирует бизнес-логику от SQLAlchemy и позволяет легко подменять
реализацию в тестах через протокол ApprovalRepository.
"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app import events
from app.models import ApprovalRequest, ApprovalReviewer, AuditLog, RequestStatus
from app.schemas import ApprovalRequestCreate


class ApprovalRepositoryImpl:
    """Реализация репозитория на SQLAlchemy ORM."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def _log(
        self,
        request: ApprovalRequest,
        action: str,
        actor: str,
        details: dict | None = None,
    ) -> None:
        """Записывает запись в неизменяемый аудит-журнал."""
        self._db.add(AuditLog(
            workspace_id=request.workspace_id,
            request_id=request.id,
            action=action,
            actor_user_id=actor,
            details=details,
        ))

    def create(
        self,
        workspace_id: str,
        actor_user_id: str,
        payload: ApprovalRequestCreate,
    ) -> ApprovalRequest:
        """Создаёт новую заявку и возвращает её."""
        request = ApprovalRequest(
            workspace_id=workspace_id,
            source_type=payload.source_type.value,
            source_id=payload.source_id,
            title=payload.title,
            description=payload.description,
            status=RequestStatus.pending.value,
            created_by=actor_user_id,
        )
        self._db.add(request)
        self._db.flush()

        for user_id in payload.reviewer_user_ids:
            self._db.add(ApprovalReviewer(request_id=request.id, user_id=user_id))

        self._log(request, "created", actor_user_id,
                   {"reviewer_count": len(payload.reviewer_user_ids)})
        events.emit(self._db, workspace_id, "approval.requested", {
            "request_id": request.id,
            "source_type": request.source_type,
            "source_id": request.source_id,
            "status": request.status,
        })
        self._db.flush()
        self._db.refresh(request)
        return request

    def list(
        self,
        workspace_id: str,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalRequest], int]:
        """Возвращает постраничный список заявок и их общее количество."""
        query = self._db.query(ApprovalRequest).filter(
            ApprovalRequest.workspace_id == workspace_id)
        if status_filter:
            query = query.filter(ApprovalRequest.status == status_filter)
        total = query.count()
        items = (
            query.order_by(ApprovalRequest.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return items, total

    def get(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        """Возвращает заявку или None, если не найдена."""
        return (
            self._db.query(ApprovalRequest)
            .filter(ApprovalRequest.workspace_id == workspace_id,
                     ApprovalRequest.id == request_id)
            .first()
        )

    def _ensure_pending(self, request: ApprovalRequest) -> None:
        """Проверяет, что заявка ещё в статусе pending."""
        if request.status != RequestStatus.pending.value:
            from app.exceptions import ConflictError
            raise ConflictError(
                f"request already resolved with status={request.status}")

    def approve(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        comment: str | None,
    ) -> ApprovalRequest:
        """Одобряет заявку от имени reviewer."""
        request = self.get(workspace_id, request_id)
        self._ensure_pending(request)

        request.status = RequestStatus.approved.value
        request.resolved_by = actor
        request.resolved_at = datetime.now(timezone.utc)
        request.resolution_note = comment

        self._log(request, "approved", actor, {"comment_present": bool(comment)})
        events.emit(self._db, workspace_id, "approval.approved",
                     {"request_id": request.id, "status": request.status})
        self._db.flush()
        self._db.refresh(request)
        return request

    def reject(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отклоняет заявку от имени reviewer."""
        request = self.get(workspace_id, request_id)
        self._ensure_pending(request)

        request.status = RequestStatus.rejected.value
        request.resolved_by = actor
        request.resolved_at = datetime.now(timezone.utc)
        request.resolution_note = reason

        self._log(request, "rejected", actor, {"reason_present": bool(reason)})
        events.emit(self._db, workspace_id, "approval.rejected",
                     {"request_id": request.id, "status": request.status})
        self._db.flush()
        self._db.refresh(request)
        return request

    def cancel(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отменяет заявку от имени автора."""
        request = self.get(workspace_id, request_id)
        self._ensure_pending(request)

        request.status = RequestStatus.cancelled.value
        request.resolved_by = actor
        request.resolved_at = datetime.now(timezone.utc)
        request.resolution_note = reason

        self._log(request, "cancelled", actor, {"reason_present": bool(reason)})
        events.emit(self._db, workspace_id, "approval.cancelled",
                     {"request_id": request.id, "status": request.status})
        self._db.flush()
        self._db.refresh(request)
        return request
