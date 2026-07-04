"""Unit-тесты для ApprovalServiceImpl с моками репозитория.

Покрывают бизнес-логику без обращения к базе данных.
"""

import pytest
from unittest.mock import MagicMock, Mock

from app.exceptions import ForbiddenError, NotFoundError
from app.interfaces import ApprovalRepository
from app.models import ApprovalRequest, ApprovalReviewer, RequestStatus
from app.schemas import ApprovalRequestCreate, SourceType
from app.services.approval_service import ApprovalServiceImpl


@pytest.fixture
def mock_repo() -> ApprovalRepository:
    """Создаёт мок репозитория."""
    repo = Mock(spec=ApprovalRepository)
    return repo


@pytest.fixture
def mock_db():
    """Создаёт мок сессии БД."""
    return Mock()


@pytest.fixture
def service(mock_db, mock_repo) -> ApprovalServiceImpl:
    """Создаёт сервис с мокнутым репозиторием."""
    return ApprovalServiceImpl(mock_db, mock_repo)


class TestApprovalServiceCreate:
    """Тесты создания заявок."""

    def test_create_request_delegates_to_repo(self, service, mock_repo):
        """Проверяет, что создание заявки делегируется репозиторию."""
        workspace_id = "ws_1"
        user_id = "usr_1"
        payload = ApprovalRequestCreate(
            source_type=SourceType.publication,
            source_id="pub_123",
            title="Test",
            description="Desc",
            reviewer_user_ids=["rev_1"],
        )

        service.create_request(workspace_id, user_id, payload)

        mock_repo.create.assert_called_once_with(
            workspace_id, user_id, payload)

    def test_create_request_returns_result(self, service, mock_repo):
        """Проверяет, что результат создания возвращается из репозитория."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_repo.create.return_value = mock_request

        result = service.create_request("ws_1", "usr_1",
                                         ApprovalRequestCreate(
                                             source_type=SourceType.publication,
                                             source_id="pub_123",
                                             title="Test",
                                             reviewer_user_ids=["rev_1"],
                                         ))

        assert result == mock_request


class TestApprovalServiceGet:
    """Тесты получения заявок."""

    def test_get_request_delegates_to_repo(self, service, mock_repo):
        """Проверяет, что получение заявки делегируется репозиторию."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_repo.get.return_value = mock_request

        result = service.get_request("ws_1", "req_123")

        mock_repo.get.assert_called_once_with("ws_1", "req_123")
        assert result == mock_request

    def test_get_request_returns_404_if_not_found(self, service, mock_repo):
        """Проверяет, что возвращается 404, если заявка не найдена."""
        mock_repo.get.return_value = None

        with pytest.raises(NotFoundError) as exc_info:
            service.get_request("ws_1", "not_found")

        assert "approval request not found" in str(exc_info.value)


class TestApprovalServiceApprove:
    """Тесты одобрения заявок."""

    def test_approve_request_by_reviewer_success(self, service, mock_repo):
        """Проверяет, что reviewer может одобрить заявку."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_request.status = RequestStatus.pending.value
        mock_request.reviewers = [
            Mock(user_id="rev_1"),
            Mock(user_id="rev_2"),
        ]
        mock_repo.get.return_value = mock_request
        mock_repo.approve.return_value = mock_request

        result = service.approve_request("ws_1", "req_1", "rev_1", "ok")

        mock_repo.get.assert_called_once_with("ws_1", "req_1")
        mock_repo.approve.assert_called_once_with("ws_1", "req_1", "rev_1", "ok")
        assert result == mock_request

    def test_approve_request_by_non_reviewer_forbidden(self, service, mock_repo):
        """Проверяет, что не-reviewer не может одобрить заявку."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_request.status = RequestStatus.pending.value
        mock_request.reviewers = [Mock(user_id="rev_1")]
        mock_repo.get.return_value = mock_request

        with pytest.raises(ForbiddenError) as exc_info:
            service.approve_request("ws_1", "req_1", "non_reviewer", "ok")

        assert "only an assigned reviewer" in str(exc_info.value)
        mock_repo.approve.assert_not_called()


class TestApprovalServiceReject:
    """Тесты отклонения заявок."""

    def test_reject_request_by_reviewer_success(self, service, mock_repo):
        """Проверяет, что reviewer может отклонить заявку."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_request.status = RequestStatus.pending.value
        mock_request.reviewers = [Mock(user_id="rev_1")]
        mock_repo.get.return_value = mock_request
        mock_repo.reject.return_value = mock_request

        result = service.reject_request("ws_1", "req_1", "rev_1", "reason")

        mock_repo.reject.assert_called_once_with("ws_1", "req_1", "rev_1", "reason")
        assert result == mock_request

    def test_reject_request_by_non_reviewer_forbidden(self, service, mock_repo):
        """Проверяет, что не-reviewer не может отклонить заявку."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_request.status = RequestStatus.pending.value
        mock_request.reviewers = [Mock(user_id="rev_1")]
        mock_repo.get.return_value = mock_request

        with pytest.raises(ForbiddenError):
            service.reject_request("ws_1", "req_1", "non_reviewer", "reason")

        mock_repo.reject.assert_not_called()


class TestApprovalServiceCancel:
    """Тесты отмены заявок."""

    def test_cancel_request_by_creator_success(self, service, mock_repo):
        """Проверяет, что автор может отменить заявку."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_request.status = RequestStatus.pending.value
        mock_request.created_by = "creator_1"
        mock_repo.get.return_value = mock_request
        mock_repo.cancel.return_value = mock_request

        result = service.cancel_request("ws_1", "req_1", "creator_1", "reason")

        mock_repo.cancel.assert_called_once_with("ws_1", "req_1", "creator_1", "reason")
        assert result == mock_request

    def test_cancel_request_by_non_creator_forbidden(self, service, mock_repo):
        """Проверяет, что не-автор не может отменить заявку."""
        mock_request = Mock(spec=ApprovalRequest)
        mock_request.status = RequestStatus.pending.value
        mock_request.created_by = "creator_1"
        mock_repo.get.return_value = mock_request

        with pytest.raises(ForbiddenError):
            service.cancel_request("ws_1", "req_1", "non_creator", "reason")

        mock_repo.cancel.assert_not_called()


class TestApprovalServiceList:
    """Тесты списка заявок."""

    def test_list_requests_delegates_to_repo(self, service, mock_repo):
        """Проверяет, что список заявок делегируется репозиторию."""
        mock_items = [Mock(spec=ApprovalRequest), Mock(spec=ApprovalRequest)]
        mock_repo.list.return_value = (mock_items, 10)

        items, total = service.list_requests("ws_1", None, 20, 0)

        mock_repo.list.assert_called_once_with("ws_1", None, 20, 0)
        assert items == mock_items
        assert total == 10
