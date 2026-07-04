"""Protocol-интерфейсы для repository и service слоёв.

Позволяют легко подменять реализации в тестах через Dependency Injection.
"""

from typing import Protocol, runtime_checkable

from app.models import ApprovalRequest
from app.schemas import ApprovalRequestCreate


@runtime_checkable
class ApprovalRepository(Protocol):
    """Интерфейс репозитория заявок на согласование."""

    def create(
        self,
        workspace_id: str,
        actor_user_id: str,
        payload: ApprovalRequestCreate,
    ) -> ApprovalRequest:
        """Создаёт новую заявку и возвращает её."""
        ...

    def list(
        self,
        workspace_id: str,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalRequest], int]:
        """Возвращает постраничный список заявок и их общее количество."""
        ...

    def get(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        """Возвращает заявку по её идентификатору."""
        ...

    def approve(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        comment: str | None,
    ) -> ApprovalRequest:
        """Одобряет заявку от имя reviewer."""
        ...

    def reject(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отклоняет заявку от имени reviewer."""
        ...

    def cancel(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отменяет заявку от имени автора."""
        ...


@runtime_checkable
class ApprovalService(Protocol):
    """Интерфейс сервиса согласования — оркестрирует бизнес-логику."""

    def create_request(
        self,
        workspace_id: str,
        actor_user_id: str,
        payload: ApprovalRequestCreate,
    ) -> ApprovalRequest:
        """Создаёт заявку с валидацией и аудит-логом."""
        ...

    def list_requests(
        self,
        workspace_id: str,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalRequest], int]:
        """Возвращает список заявок с пагинацией."""
        ...

    def get_request(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        """Возвращает заявку или 404."""
        ...

    def approve_request(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        comment: str | None,
    ) -> ApprovalRequest:
        """Одобряет заявку с проверкой прав."""
        ...

    def reject_request(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отклоняет заявку с проверкой прав."""
        ...

    def cancel_request(
        self,
        workspace_id: str,
        request_id: str,
        actor: str,
        reason: str,
    ) -> ApprovalRequest:
        """Отменяет заявку с проверкой прав."""
        ...
