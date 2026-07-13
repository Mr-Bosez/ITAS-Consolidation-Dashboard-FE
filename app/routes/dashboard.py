from __future__ import annotations

from io import BytesIO, StringIO
import csv

from flask import (
    Blueprint,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from app.data.mock_data import store
from app.services.sync_service import sync_all, sync_selected


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/")
def index():
    return redirect(url_for("dashboard.dashboard"))


@dashboard_bp.get("/dashboard")
def dashboard():
    month = request.args.get("month")
    if month:
        store.set_month(month)
    state = store.get_state()
    return render_template("dashboard.html", state=state)


@dashboard_bp.get("/api/dashboard-state")
def dashboard_state():
    month = request.args.get("month")
    if month:
        store.set_month(month)
    return jsonify(store.get_state())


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


@dashboard_bp.get("/api/export")
def api_export():
    state = store.get_state()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Employee ID", "Employee Name", "Leave Days (Month)"])
    for employee in state["employees"]:
        days = ",".join(str(day) for day in employee["leave_days"])
        writer.writerow([employee["employee_id"], employee["name"], days])

    mem = BytesIO(output.getvalue().encode("utf-8"))
    return send_file(
        mem,
        as_attachment=True,
        download_name="leave_sync_report.csv",
        mimetype="text/csv",
    )
