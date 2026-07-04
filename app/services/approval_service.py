"""Слой сервиса: оркестрирует бизнес-логику и валидацию.

Зависит от протокола ApprovalRepository, что позволяет подменять
реализацию в unit-тестах без обращения к базе данных.
"""
import logging

from sqlalchemy.orm import Session

from app.exceptions import ForbiddenError, NotFoundError
from app.interfaces import ApprovalRepository
from app.logger import logger
from app.models import ApprovalRequest
from app.schemas import ApprovalRequestCreate


class ApprovalServiceImpl:
    """Реализация сервиса согласования с проверкой бизнес-правил."""

    def __init__(self, db: Session, repository: ApprovalRepository) -> None:
        self._db = db
        self._repo = repository

    def create_request(
        self,
        workspace_id: str,
        actor_user_id: str,
        payload: ApprovalRequestCreate,
    ) -> ApprovalRequest:
        """Создаёт заявку с валидацией и аудит-логом.

        Args:
            workspace_id: идентификатор workspace.
            actor_user_id: пользователь, создающий заявку.
            payload: данные для создания заявки.

        Returns:
            Созданную заявку.
        """
        logger.info("service.create_request",
                     extra={"workspace_id": workspace_id, "actor": actor_user_id})
        return self._repo.create(workspace_id, actor_user_id, payload)

    def list_requests(
        self,
        workspace_id: str,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalRequest], int]:
        """Возвращает список заявок с пагинацией.

        Args:
            workspace_id: идентификатор workspace.
            status_filter: фильтр по статусу (None = все).
            limit: размер страницы.
            offset: смещение.

        Returns:
            Кортеж (items, total).
        """
        return self._repo.list(workspace_id, status_filter, limit, offset)

    def get_request(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        """Возвращает заявку или 404.

        Args:
            workspace_id: идентификатор workspace.
            request_id: идентификатор заявки.

        Returns:
            Найденную заявку.

        Raises:
            NotFoundError: если заявка не найдена.
        """
        request = self._repo.get(workspace_id, request_id)
        if request is None:
            raise NotFoundError("approval request not found")
        return request

    def approve_request(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        comment: str | None,
    ) -> ApprovalRequest:
        """Одобряет заявку с проверкой прав.

        Только назначенный reviewer может одобрить заявку.

        Raises:
            NotFoundError: если заявка не найдена.
            ForbiddenError: если actor не является reviewer.
        """
        request = self.get_request(workspace_id, request_id)
        reviewer_ids = {r.user_id for r in request.reviewers}
        if actor not in reviewer_ids:
            raise ForbiddenError("only an assigned reviewer can approve this request")
        return self._repo.approve(workspace_id, request_id, actor, comment)

    def reject_request(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отклоняет заявку с проверкой прав.

        Только назначенный reviewer может отклонить заявку.

        Raises:
            NotFoundError: если заявка не найдена.
            ForbiddenError: если actor не является reviewer.
        """
        request = self.get_request(workspace_id, request_id)
        reviewer_ids = {r.user_id for r in request.reviewers}
        if actor not in reviewer_ids:
            raise ForbiddenError("only an assigned reviewer can reject this request")
        return self._repo.reject(workspace_id, request_id, actor, reason)

    def cancel_request(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отменяет заявку с проверкой прав.

        Только автор заявки может её отменить.

        Raises:
            NotFoundError: если заявка не найдена.
            ForbiddenError: если actor не является автором.
        """
        request = self.get_request(workspace_id, request_id)
        if actor != request.created_by:
            raise ForbiddenError("only the requester who created the request can cancel it")
        return self._repo.cancel(workspace_id, request_id, actor, reason)


def get_approval_service(db: Session) -> ApprovalServiceImpl:
    """Фабрика сервиса: создаёт сервис с repository на базе данной сессии БД.

    Args:
        db: сессия базы данных.

    Returns:
        ApprovalServiceImpl: сервис согласования.
    """
    from app.repositories.approval_repository import ApprovalRepositoryImpl
    return ApprovalServiceImpl(db, ApprovalRepositoryImpl(db))
