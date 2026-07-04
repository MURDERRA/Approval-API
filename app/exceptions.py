class ApprovalError(Exception):
    """Базовая ошибка домена. Сообщение не должно содержать чувствительных данных."""

    status_code = 400

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFoundError(ApprovalError):
    status_code = 404


class ConflictError(ApprovalError):
    status_code = 409


class ForbiddenError(ApprovalError):
    status_code = 403


class UnauthorizedError(ApprovalError):
    status_code = 401
