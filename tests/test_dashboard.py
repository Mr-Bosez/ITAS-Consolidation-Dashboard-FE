from app import create_app


def _client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_dashboard_page_loads() -> None:
    client = _client()
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"E-Leave &amp; ITAS Sync Dashboard" in response.data


def test_sync_all_endpoint_returns_state() -> None:
    client = _client()
    response = client.post("/api/sync/all", json={})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert "state" in payload
    assert "summary" in payload["state"]
    assert payload["email_notification"]["show_popup"] is True
    assert payload["email_notification"]["template_name"] == "leave-sync-update"
    assert payload["email_notification"]["delivery_status"] == "prepared"


def test_sync_selected_endpoint_returns_result() -> None:
    client = _client()
    response = client.post(
        "/api/sync/selected", json={"employee_ids": ["EMP-001", "EMP-003"]}
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["result"]["employees_touched"] >= 1
    assert payload["email_notification"]["show_popup"] is True
    assert payload["email_notification"]["recipient_count"] >= 1


def test_sync_selected_requires_selected_rows() -> None:
    client = _client()
    response = client.post("/api/sync/selected", json={"employee_ids": []})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["result"]["employees_touched"] == 0
    assert payload["email_notification"]["sent"] is False
    assert payload["email_notification"]["reason"] == "no_selection"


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


def test_notification_update_saves_smtp_configuration() -> None:
    client = _client()
    response = client.post(
        "/api/notifications/update",
        json={
            "recipients_value": "Admin@ups.com,lead@ups.com",
            "smtp_from_email": "Admin@ups.com",
            "smtp_host": "smtp.office365.com",
            "smtp_port": "587",
            "smtp_username": "Admin@ups.com",
            "smtp_password": "demo-secret",
            "smtp_use_tls": True,
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"]["notifications"]["recipients_value"] == "Admin@ups.com,lead@ups.com"
    assert payload["state"]["notifications"]["smtp"]["host"] == "smtp.office365.com"
    assert payload["state"]["notifications"]["smtp"]["from_email"] == "Admin@ups.com"


def test_sync_all_simulates_email_send_when_smtp_is_configured_in_testing() -> None:
    client = _client()
    client.post(
        "/api/notifications/update",
        json={
            "recipients_value": "Admin@ups.com",
            "smtp_from_email": "Admin@ups.com",
            "smtp_host": "smtp.office365.com",
            "smtp_port": "587",
            "smtp_username": "Admin@ups.com",
            "smtp_password": "demo-secret",
            "smtp_use_tls": True,
        },
    )
    response = client.post("/api/sync/all", json={})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["email_notification"]["sent"] is True
    assert payload["email_notification"]["delivery_status"] == "simulated"


def test_export_endpoint_returns_csv() -> None:
    client = _client()
    response = client.get("/api/export")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"


def test_filter_endpoint_supports_year_range_and_search() -> None:
    client = _client()
    response = client.post(
        "/api/dashboard/filter",
        json={
            "year": 2030,
            "month_value": "07",
            "search": "Sarah",
            "environment": "PROD",
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"]["year"] == 2030
    assert payload["state"]["month"] == "2030-07"
    assert payload["state"]["employee_visible"] >= 1


def test_environment_select_updates_state() -> None:
    client = _client()
    response = client.post("/api/environment/select", json={"environment": "UAT"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"]["active_environment"] == "UAT"
    assert payload["state"]["environment_connections"]["eleave"]["title"] == "e-Leave (UAT)"


def test_retry_endpoint_converts_failed_row() -> None:
    client = _client()
    current_state = client.get("/api/dashboard-state").get_json()
    retry_index = next(
        index
        for index, row in enumerate(current_state["sync_history"])
        if row["action"] == "retry"
    )
    response = client.post("/api/history/retry", json={"index": retry_index})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["row"]["status"] == "Success"
    assert payload["row"]["action"] == "check"


def test_employees_page_endpoint_returns_paginated_rows() -> None:
    client = _client()
    response = client.post("/api/employees/page", json={"offset": 0, "limit": 10})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert len(payload["employees"]) == 10
    assert payload["total"] >= 10


def test_search_suggestions_endpoint_returns_matches() -> None:
    client = _client()
    response = client.post("/api/search/suggestions", json={"query": "mar"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert len(payload["suggestions"]) >= 1


def test_filter_endpoint_supports_selected_suggestion_format() -> None:
    client = _client()
    response = client.post(
        "/api/dashboard/filter",
        json={
            "year": 2026,
            "month_value": "08",
            "search": "Sarah Jenkins (EMP-002)",
            "environment": "PROD",
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"]["employee_visible"] == 1


def test_filter_endpoint_clear_search_resets_results() -> None:
    client = _client()
    client.post(
        "/api/dashboard/filter",
        json={
            "year": 2026,
            "month_value": "08",
            "search": "EMP-002",
            "environment": "PROD",
        },
    )
    response = client.post(
        "/api/dashboard/filter",
        json={
            "year": 2026,
            "month_value": "08",
            "search": "",
            "environment": "PROD",
        },
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"]["search_term"] == ""
    assert payload["state"]["employee_visible"] == payload["state"]["employee_total"]


def test_connection_test_endpoint_is_deterministic_by_environment() -> None:
    client = _client()
    uat_response = client.post("/api/connection/test", json={"environment": "UAT"})
    assert uat_response.status_code == 200
    uat_payload = uat_response.get_json()
    assert uat_payload["ok"] is True
    assert uat_payload["success"] is True

    prod_response = client.post("/api/connection/test", json={"environment": "PROD"})
    assert prod_response.status_code == 200
    prod_payload = prod_response.get_json()
    assert prod_payload["ok"] is True
    assert prod_payload["success"] is False
