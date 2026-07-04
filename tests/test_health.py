def test_health(app_client):
    resp = app_client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ready(app_client):
    resp = app_client.get("/ready")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ready"}
