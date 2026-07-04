"""Модуль аутентификации и авторизации.

Использует заглушку на основе заголовков:
- X-Workspace-Id: workspace, от имени которого выполняется запрос
- X-User-Id: пользователь, выполняющий запрос
- X-Actions: список разрешённых действий через запятую

Действия: approval:read, approval:create, approval:decide, approval:cancel
"""

from dataclasses import dataclass

from fastapi import Depends, Header, Path

from app.exceptions import ForbiddenError, UnauthorizedError
from app.logger import logger

ALL_ACTIONS = frozenset({
    "approval:read",
    "approval:create",
    "approval:decide",
    "approval:cancel",
})


@dataclass(frozen=True)
class Principal:
    """Контекст аутентификации: workspace, пользователь и разрешённые действия."""

    workspace_id: str
    user_id: str
    actions: frozenset[str]

    def require(self, action: str) -> None:
        """Проверяет наличие требуемого действия.

        Args:
            action: требуемое действие (например, "approval:create").

        Raises:
            ForbiddenError: если действия нет в списке разрешённых.
        """
        if action not in self.actions:
            logger.warning(
                "forbidden_action_attempt",
                extra={
                    "workspace_id": self.workspace_id,
                    "user_id": self.user_id,
                    "required_action": action,
                    "available_actions": list(self.actions),
                },
            )
            raise ForbiddenError(f"missing required action: {action}")


def get_principal(
    workspace_id: str = Path(...),
    x_workspace_id: str | None = Header(default=None, alias="X-Workspace-Id"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_actions: str | None = Header(default=None, alias="X-Actions"),
) -> Principal:
    """Читает auth-заголовки и проверяет, что workspace в заголовке совпадает с путём.

    Формат заголовков:
    X-Workspace-Id: ws_1
    X-User-Id: usr_1
    X-Actions: approval:read,approval:create,approval:decide,approval:cancel

    Args:
        workspace_id: workspace из пути URL.
        x_workspace_id: workspace из заголовка.
        x_user_id: пользователь из заголовка.
        x_actions: список действий из заголовка.

    Returns:
        Principal: объект с контекстом аутентификации.

    Raises:
        UnauthorizedError: если отсутствуют обязательные заголовки.
        ForbiddenError: если workspace в заголовке не совпадает с путём.
    """
    if not x_workspace_id or not x_user_id or x_actions is None:
        logger.warning(
            "missing_auth_headers",
            extra={
                "x_workspace_id": x_workspace_id,
                "x_user_id": x_user_id,
                "x_actions": x_actions,
            },
        )
        raise UnauthorizedError(
            "X-Workspace-Id, X-User-Id and X-Actions headers are required"
        )

    if x_workspace_id != workspace_id:
        logger.warning(
            "workspace_mismatch",
            extra={
                "path_workspace": workspace_id,
                "header_workspace": x_workspace_id,
            },
        )
        raise ForbiddenError("workspace header does not match workspace in path")

    actions = frozenset(a.strip() for a in x_actions.split(",") if a.strip())
    logger.info(
        "principal_created",
        extra={
            "workspace_id": x_workspace_id,
            "user_id": x_user_id,
            "actions": list(actions),
        },
    )
    return Principal(workspace_id=x_workspace_id, user_id=x_user_id, actions=actions)
