from app import create_app


def _client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_dashboard_page_loads() -> None:
    client = _client()
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"Leave Sync Dashboard" in response.data


def test_sync_all_endpoint_returns_state() -> None:
    client = _client()
    response = client.post("/api/sync/all", json={})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert "state" in payload
    assert "summary" in payload["state"]


def test_sync_selected_endpoint_returns_result() -> None:
    client = _client()
    response = client.post(
        "/api/sync/selected", json={"employee_ids": ["EMP-001", "EMP-003"]}
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["result"]["employees_touched"] >= 1


def test_schedule_update_endpoint() -> None:
    client = _client()
    response = client.post(
        "/api/schedule/update", json={"time": "03:00 AM", "active": False}
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"]["schedule"]["time"] == "03:00 AM"
    assert payload["state"]["schedule"]["active"] is False


def test_export_endpoint_returns_csv() -> None:
    client = _client()
    response = client.get("/api/export")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
