"""Тесты rate limiting для API."""

import time

from tests.conftest import ALL_ACTIONS, auth_headers

WS1 = "ws_1"

BASE_PAYLOAD = {
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"],
}


def test_rate_limit_headers_present(app_client):
    """Проверяет, что заголовки rate limiting присутствуют в ответе."""
    headers = auth_headers(WS1, "usr_owner", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests",
        json=BASE_PAYLOAD,
        headers=headers,
    )
    assert resp.status_code == 201
    assert "X-RateLimit-Limit" in resp.headers
    assert "X-RateLimit-Remaining" in resp.headers
