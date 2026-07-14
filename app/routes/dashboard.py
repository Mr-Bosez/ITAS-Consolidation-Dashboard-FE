from __future__ import annotations

from io import BytesIO, StringIO
import csv

from flask import (
    Blueprint,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from app.data.mock_data import store
from app.services.sync_service import sync_all, sync_selected
from app.database import db_manager
from app.services.db_connection_test import DatabaseConnectionTester


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/")
def index():
    return redirect(url_for("dashboard.dashboard"))


@dashboard_bp.get("/dashboard")
def dashboard():
    _apply_dashboard_filters(request.args)
    state = store.get_state()
    response = make_response(render_template("dashboard.html", state=state))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@dashboard_bp.get("/api/dashboard-state")
def dashboard_state():
    _apply_dashboard_filters(request.args)
    return jsonify(store.get_state())


@dashboard_bp.post("/api/dashboard/filter")
def api_dashboard_filter():
    payload = request.get_json(silent=True) or {}
    _apply_dashboard_filters(payload)
    return jsonify({"ok": True, "state": store.get_state()})


@dashboard_bp.post("/api/sync/all")
def api_sync_all():
    result = sync_all()
    return jsonify({"ok": True, **result, "state": store.get_state()})


@dashboard_bp.post("/api/sync/selected")
def api_sync_selected():
    payload = request.get_json(silent=True) or {}
    employee_ids = payload.get("employee_ids", [])
    result = sync_selected(employee_ids)
    return jsonify({"ok": True, **result, "state": store.get_state()})


@dashboard_bp.post("/api/schedule/update")
def api_schedule_update():
    payload = request.get_json(silent=True) or {}
    run_time = payload.get("time", "02:00 AM")
    active = bool(payload.get("active", True))
    store.set_schedule(run_time, active)
    return jsonify({"ok": True, "state": store.get_state()})


@dashboard_bp.post("/api/environment/select")
def api_environment_select():
    payload = request.get_json(silent=True) or {}
    environment = payload.get("environment", "PROD")
    store.set_environment(environment)
    return jsonify({"ok": True, "state": store.get_state()})


@dashboard_bp.post("/api/notifications/update")
def api_notifications_update():
    payload = request.get_json(silent=True) or {}
    store.set_notification_preferences(
        enabled=payload.get("enabled"),
        notify_employee=payload.get("notify_employee"),
        notify_manager=payload.get("notify_manager"),
        recipients_value=payload.get("recipients_value"),
        smtp_from_email=payload.get("smtp_from_email"),
        smtp_host=payload.get("smtp_host"),
        smtp_port=payload.get("smtp_port"),
        smtp_username=payload.get("smtp_username"),
        smtp_password=payload.get("smtp_password"),
        smtp_use_tls=payload.get("smtp_use_tls"),
    )
    return jsonify({"ok": True, "state": store.get_state()})


@dashboard_bp.post("/api/history/retry")
def api_history_retry():
    payload = request.get_json(silent=True) or {}
    index = int(payload.get("index", -1))
    row = store.retry_sync_run(index)
    return jsonify({"ok": True, "row": row, "state": store.get_state()})


@dashboard_bp.post("/api/employees/page")
def api_employees_page():
    payload = request.get_json(silent=True) or {}
    offset = int(payload.get("offset", 0))
    limit = int(payload.get("limit", 20))
    search_term = payload.get("search") or payload.get("search_term") or ""
    page = store.get_employee_page(offset, limit, search_term)
    return jsonify({"ok": True, **page})


@dashboard_bp.post("/api/search/suggestions")
def api_search_suggestions():
    payload = request.get_json(silent=True) or {}
    query = payload.get("query", "")
    suggestions = store.get_search_suggestions(query)
    return jsonify({"ok": True, "suggestions": suggestions})


@dashboard_bp.post("/api/connection/test")
def api_connection_test():
    payload = request.get_json(silent=True) or {}
    environment = payload.get("environment")
    result = store.test_connection(environment)
    return jsonify({"ok": True, **result})


@dashboard_bp.get("/api/test")
def api_test():
    return jsonify({"ok": True, "message": "API is working"})


@dashboard_bp.get("/api/database/status")
def api_database_status():
    """Get the connection status of both databases."""
    try:
        status = db_manager.get_all_status()
        return jsonify({
            "ok": True,
            "databases": status,
            "timestamp": __import__("datetime").datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "error": str(e)
        }), 500


@dashboard_bp.get("/api/database/diagnose")
def api_database_diagnose():
    """Run full database connection diagnostics."""
    try:
        results = DatabaseConnectionTester.test_all_databases()
        return jsonify({
            "ok": True,
            "diagnostics": results,
            "timestamp": __import__("datetime").datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "error": str(e)
        }), 500


@dashboard_bp.post("/api/database/reconnect")
def api_database_reconnect():
    """Attempt to reconnect to e-leave database."""
    try:
        result = db_manager.reconnect()
        status = db_manager.get_all_status()
        return jsonify({
            "ok": True,
            "result": result,
            "databases": status,
            "timestamp": __import__("datetime").datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "error": str(e)
        }), 500


@dashboard_bp.get("/api/export")
def api_export():
    state = store.get_state()
    month_label = state.get("month_label", "")
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Employee ID", "Employee Name", "Leave Days", "Month"])
    for employee in state["employees"]:
        days = ",".join(str(day) for day in employee["leave_days"])
        writer.writerow([employee["employee_id"], employee["name"], days, month_label])

    mem = BytesIO(output.getvalue().encode("utf-8"))
    return send_file(
        mem,
        as_attachment=True,
        download_name="leave_sync_report.csv",
        mimetype="text/csv",
    )


def _apply_dashboard_filters(source) -> None:
    environment = source.get("environment")
    if environment:
        store.set_environment(environment)

    year = source.get("year")
    month_value = source.get("month_value") or source.get("month")
    if year and month_value:
        month_fragment = str(month_value)[-2:]
        store.set_month(f"{int(year)}-{month_fragment}")
    elif month_value and isinstance(month_value, str) and len(month_value) == 7:
        store.set_month(month_value)

    if "search" in source:
        search_term = source.get("search")
    elif "search_term" in source:
        search_term = source.get("search_term")
    else:
        search_term = None
    if search_term is not None:
        store.set_search_term(search_term)
