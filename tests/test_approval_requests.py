from tests.conftest import ALL_ACTIONS, auth_headers

WS1 = "ws_1"
WS2 = "ws_2"

BASE_PAYLOAD = {
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"],
}


def create_request(client, workspace_id=WS1, actor="usr_owner", payload=None, idem_key=None):
    headers = auth_headers(workspace_id, actor, ALL_ACTIONS)
    if idem_key:
        headers["Idempotency-Key"] = idem_key
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json=payload or BASE_PAYLOAD,
        headers=headers,
    )


def test_missing_auth_headers_returns_401(app_client):
    resp = app_client.post(f"/api/v1/workspaces/{WS1}/approval-requests", json=BASE_PAYLOAD)
    assert resp.status_code == 401


def test_workspace_header_mismatch_returns_403(app_client):
    headers = auth_headers(WS2, "usr_owner", ALL_ACTIONS)
    resp = app_client.post(f"/api/v1/workspaces/{WS1}/approval-requests", json=BASE_PAYLOAD, headers=headers)
    assert resp.status_code == 403


def test_missing_scope_returns_403(app_client):
    headers = auth_headers(WS1, "usr_owner", ["approval:read"])
    resp = app_client.post(f"/api/v1/workspaces/{WS1}/approval-requests", json=BASE_PAYLOAD, headers=headers)
    assert resp.status_code == 403


def test_create_request_success(app_client):
    resp = create_request(app_client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "pending"
    assert body["sourceType"] == "publication"
    assert body["sourceId"] == "pub_123"
    assert sorted(body["reviewerUserIds"]) == ["usr_1", "usr_2"]
    assert body["createdBy"] == "usr_owner"
    assert body["id"]


def test_create_request_invalid_source_type(app_client):
    payload = dict(BASE_PAYLOAD, sourceType="not_a_type")
    resp = create_request(app_client, payload=payload)
    assert resp.status_code == 422


def test_create_request_empty_reviewers_rejected(app_client):
    payload = dict(BASE_PAYLOAD, reviewerUserIds=[])
    resp = create_request(app_client, payload=payload)
    assert resp.status_code == 422


def test_create_request_duplicate_reviewers_rejected(app_client):
    payload = dict(BASE_PAYLOAD, reviewerUserIds=["usr_1", "usr_1"])
    resp = create_request(app_client, payload=payload)
    assert resp.status_code == 422


def test_get_request(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_1", ["approval:read"])
    resp = app_client.get(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_get_missing_request_returns_404(app_client):
    headers = auth_headers(WS1, "usr_1", ["approval:read"])
    resp = app_client.get(f"/api/v1/workspaces/{WS1}/approval-requests/does-not-exist", headers=headers)
    assert resp.status_code == 404


def test_list_requests(app_client):
    create_request(app_client)
    create_request(app_client, payload=dict(BASE_PAYLOAD, sourceId="pub_456"))
    headers = auth_headers(WS1, "usr_1", ["approval:read"])
    resp = app_client.get(f"/api/v1/workspaces/{WS1}/approval-requests", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert len(body["items"]) == 2


def test_list_requests_filter_by_status(app_client):
    created = create_request(app_client).json()
    create_request(app_client, payload=dict(BASE_PAYLOAD, sourceId="pub_456"))
    approve_headers = auth_headers(WS1, "usr_1", ALL_ACTIONS)
    app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/approve",
        json={"comment": "ok"}, headers=approve_headers)

    headers = auth_headers(WS1, "usr_1", ["approval:read"])
    resp = app_client.get(
        f"/api/v1/workspaces/{WS1}/approval-requests?status=pending", headers=headers)
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["sourceId"] == "pub_456"


def test_workspace_isolation(app_client):
    created = create_request(app_client, workspace_id=WS1).json()

    headers_ws2 = auth_headers(WS2, "usr_1", ["approval:read"])
    resp = app_client.get(
        f"/api/v1/workspaces/{WS2}/approval-requests/{created['id']}", headers=headers_ws2)
    assert resp.status_code == 404

    list_resp = app_client.get(f"/api/v1/workspaces/{WS2}/approval-requests", headers=headers_ws2)
    assert list_resp.json()["total"] == 0


def test_approve_by_reviewer_success(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_1", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "approved"
    assert body["resolvedBy"] == "usr_1"
    assert body["resolutionNote"] == "Approved"
    assert body["resolvedAt"] is not None


def test_approve_by_non_reviewer_forbidden(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_stranger", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"}, headers=headers)
    assert resp.status_code == 403


def test_reject_by_reviewer_success(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_2", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/reject",
        json={"reason": "Brand tone is wrong"}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "rejected"
    assert body["resolutionNote"] == "Brand tone is wrong"


def test_reject_requires_reason(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_2", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/reject",
        json={"reason": ""}, headers=headers)
    assert resp.status_code == 422


def test_cancel_by_creator_success(app_client):
    created = create_request(app_client, actor="usr_owner").json()
    headers = auth_headers(WS1, "usr_owner", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/cancel",
        json={"reason": "Draft was removed"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_cancel_by_non_creator_forbidden(app_client):
    created = create_request(app_client, actor="usr_owner").json()
    headers = auth_headers(WS1, "usr_1", ALL_ACTIONS)
    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/cancel",
        json={"reason": "Draft was removed"}, headers=headers)
    assert resp.status_code == 403


def test_cannot_transition_after_final_state(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_1", ALL_ACTIONS)
    app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/approve",
        json={"comment": "ok"}, headers=headers)

    resp = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/reject",
        json={"reason": "too late"}, headers=headers)
    assert resp.status_code == 409

    resp_cancel = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/cancel",
        json={"reason": "too late"}, headers=auth_headers(WS1, "usr_owner", ALL_ACTIONS))
    assert resp_cancel.status_code == 409


def test_idempotent_create_returns_same_request(app_client):
    key = "client-key-1"
    resp1 = create_request(app_client, idem_key=key)
    resp2 = create_request(app_client, idem_key=key)
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    assert resp1.json()["id"] == resp2.json()["id"]

    headers = auth_headers(WS1, "usr_1", ["approval:read"])
    listed = app_client.get(f"/api/v1/workspaces/{WS1}/approval-requests", headers=headers)
    assert listed.json()["total"] == 1


def test_idempotent_create_conflict_on_different_body(app_client):
    key = "client-key-2"
    create_request(app_client, idem_key=key)
    resp = create_request(app_client, payload=dict(BASE_PAYLOAD, sourceId="different"), idem_key=key)
    assert resp.status_code == 409


def test_idempotent_decision_returns_same_result(app_client):
    created = create_request(app_client).json()
    headers = auth_headers(WS1, "usr_1", ALL_ACTIONS)
    headers["Idempotency-Key"] = "decision-key-1"
    resp1 = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"}, headers=headers)
    resp2 = app_client.post(
        f"/api/v1/workspaces/{WS1}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"}, headers=headers)
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert resp1.json() == resp2.json()


def test_no_secrets_leak_in_error_response(app_client):
    resp = app_client.post(f"/api/v1/workspaces/{WS1}/approval-requests", json=BASE_PAYLOAD)
    assert "token" not in resp.text.lower()
    assert "secret" not in resp.text.lower()
