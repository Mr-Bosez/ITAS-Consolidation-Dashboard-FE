from __future__ import annotations

from html import escape
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from flask import current_app, has_app_context
import smtplib
import ssl
from typing import Dict, List

from app.data.mock_data import store
from app.services.reconciliation import LeaveRecord, find_discrepancies


def sync_all() -> Dict:
    result = store.apply_sync([])
    discrepancies = _mock_discrepancies()
    email_notification = _build_email_notification(
        sync_scope="all employees",
        employee_ids=[],
        result=result,
        discrepancies=discrepancies,
    )
    return {
        "result": result,
        "discrepancies": discrepancies,
        "message": "Sync all completed.",
        "email_notification": email_notification,
    }


def sync_selected(employee_ids: List[str]) -> Dict:
    if not employee_ids:
        state = store.get_state()
        return {
            "result": {
                "synced_records": 0,
                "employees_touched": 0,
                "pending_sync": state["summary"]["pending_sync"],
            },
            "discrepancies": [],
            "message": "Select at least one employee to send a sync update.",
            "email_notification": {
                "sent": False,
                "reason": "no_selection",
            },
        }

    result = store.apply_sync(employee_ids)
    discrepancies = _mock_discrepancies(employee_ids)
    email_notification = _build_email_notification(
        sync_scope="selected employees",
        employee_ids=employee_ids,
        result=result,
        discrepancies=discrepancies,
    )
    return {
        "result": result,
        "discrepancies": discrepancies,
        "message": "Sync selected completed.",
        "email_notification": email_notification,
    }


def _build_email_notification(
    *,
    sync_scope: str,
    employee_ids: List[str],
    result: Dict,
    discrepancies: List[Dict],
) -> Dict:
    preferences = store.get_notification_preferences()
    notifications_enabled = preferences.get("enabled", False)
    employees = store.get_employees_for_sync(employee_ids)
    
    if not notifications_enabled:
        # Notifications disabled - show popup but don't send email
        mismatch_dates = sorted(set(d["date"] for d in discrepancies)) if discrepancies else []
        employees_updated = result["employees_touched"]
        return {
            "sent": False,
            "show_popup": True,
            "notifications_enabled": False,
            "delivery_status": "disabled",
            "delivery_message": "Notifications are disabled. Enable notifications to send email.",
            "delivery_label": "Mail Not Sent",
            "summary": f"{employees_updated} employee update(s) completed. Email not sent (notifications disabled).",
            "from_email": preferences.get("smtp", {}).get("from_email") or "Admin@ups.com",
            "to_recipients": [_employee_email(emp) for emp in employees],
            "cc_recipients": [mgr['email'] for mgr in _get_manager_ids([emp["employee_id"] for emp in employees])],
            "message_body": _render_email_message(),
            "mismatch_dates": mismatch_dates,
            "discrepancies": discrepancies,
        }

    recipients = _build_recipient_list(preferences, employees)
    if not recipients:
        return {
            "sent": False,
            "show_popup": False,
            "reason": "no_recipients",
        }

    environment = store.get_active_environment()
    employee_names = [employee["name"] for employee in employees]
    employee_summary = _summarize_employee_names(employee_names)
    discrepancy_count = len(discrepancies)
    smtp_config = preferences.get("smtp", {})
    from_email = smtp_config.get("from_email") or "Admin@ups.com"
    to_recipients = [_employee_email(employee) for employee in employees]
    managers = _get_manager_ids([employee["employee_id"] for employee in employees])
    cc_recipients = [mgr['email'] for mgr in managers] if managers else ["john.smith@ups.com"]
    delivery_targets = sorted(dict.fromkeys([*to_recipients, *cc_recipients]))
    headline = "Employee sync completed successfully"
    preview_lines = [
        f"From: {from_email}",
        f"To: {', '.join(to_recipients[:4])}{' ...' if len(to_recipients) > 4 else ''}",
        f"CC: {', '.join(cc_recipients) if cc_recipients else 'Manager'}",
    ]
    if employee_summary:
        preview_lines.append(f"Employees: {employee_summary}")

    preview_html = "".join(
        f"<li>{escape(line)}</li>" for line in preview_lines
    )
    subject = f"[{environment}] Leave Sync Update"
    html_body = _render_email_html(
        subject=subject,
        from_email=from_email,
        sync_scope=sync_scope,
        environment=environment,
        result=result,
        employee_summary=employee_summary,
        discrepancy_count=discrepancy_count,
        to_recipients=to_recipients,
        cc_recipients=cc_recipients,
    )
    text_body = _render_email_text(from_email, to_recipients, cc_recipients)
    delivery = _deliver_email(
        smtp_config=smtp_config,
        recipients=delivery_targets,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )
    employees_updated = result["employees_touched"]
    if delivery["delivery_status"] == "sent":
        summary = f"{employees_updated} employee update(s) completed successfully. Email sent from {from_email}."
        delivery_label = "Email Sent"
    elif delivery["delivery_status"] == "simulated":
        summary = f"{employees_updated} employee update(s) completed successfully. Email send simulated from {from_email}."
        delivery_label = "Email Ready"
    elif delivery["delivery_status"] == "prepared":
        summary = f"{employees_updated} employee update(s) completed successfully. Complete SMTP configuration to send the mail."
        delivery_label = "Configuration Needed"
    else:
        summary = f"{employees_updated} employee update(s) completed, but email delivery failed."
        delivery_label = "Email Failed"
    mismatch_dates = sorted(set(d["date"] for d in discrepancies)) if discrepancies else []
    return {
        "sent": delivery["sent"],
        "show_popup": True,
        "notifications_enabled": True,
        "delivery_status": delivery["delivery_status"],
        "delivery_message": delivery["delivery_message"],
        "delivery_label": delivery_label,
        "template_name": "leave-sync-update",
        "subject": subject,
        "from_email": from_email,
        "headline": headline,
        "summary": summary,
        "employees_updated": employees_updated,
        "recipients": delivery_targets,
        "to_recipients": to_recipients,
        "cc_recipients": cc_recipients,
        "recipient_count": len(delivery_targets),
        "template_body": text_body,
        "message_body": _render_email_message(),
        "mismatch_dates": mismatch_dates,
        "discrepancies": discrepancies,
        "preview_lines": preview_lines,
        "preview_html": preview_html,
        "html_body": html_body,
    }


def _render_email_html(
    *,
    subject: str,
    from_email: str,
    sync_scope: str,
    environment: str,
    result: Dict,
    employee_summary: str,
    discrepancy_count: int,
    to_recipients: List[str],
    cc_recipients: List[str],
) -> str:
    return (
        "<div style=\"font-family:Segoe UI,Arial,sans-serif;background:#f8fafc;padding:24px;\">"
        "<div style=\"max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;"
        "border-radius:18px;overflow:hidden;\">"
        "<div style=\"background:linear-gradient(135deg,#6b4f1d 0%,#f4b400 100%);padding:22px 24px;color:#fff;\">"
        f"<p style=\"margin:0 0 8px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;\">UPS Leave Sync</p>"
        f"<h1 style=\"margin:0;font-size:24px;line-height:1.2;\">{escape(subject)}</h1>"
        "</div>"
        "<div style=\"padding:24px;\">"
        f"<p style=\"margin:0 0 10px;color:#334155;font-size:14px;line-height:1.6;\"><strong>From:</strong> {escape(from_email)}</p>"
        f"<p style=\"margin:0 0 10px;color:#334155;font-size:14px;line-height:1.6;\"><strong>To:</strong> {escape(', '.join(to_recipients))}</p>"
        f"<p style=\"margin:0 0 18px;color:#334155;font-size:14px;line-height:1.6;\"><strong>CC:</strong> {escape(', '.join(cc_recipients) if cc_recipients else 'Manager')}</p>"
        f"<p style=\"margin:0;color:#0f172a;font-size:15px;line-height:1.8;white-space:pre-wrap;\">{escape(_render_email_message())}</p>"
        "</div></div></div>"
    )


def _render_email_text(from_email: str, to_recipients: List[str], cc_recipients: List[str]) -> str:
    return (
        f"From: {from_email}\n"
        f"To: {', '.join(to_recipients)}\n"
        f"CC: {', '.join(cc_recipients) if cc_recipients else 'Manager'}\n\n"
        f"{_render_email_message()}"
    )


def _render_email_message() -> str:
    return "Hi,\nYour leave record has been synchronized with ITAS.\n\nThanks,\nAdmin"


def _deliver_email(
    *,
    smtp_config: Dict,
    recipients: List[str],
    subject: str,
    html_body: str,
    text_body: str,
) -> Dict[str, str | bool]:
    from_email = smtp_config.get("from_email") or "Admin@ups.com"
    host = (smtp_config.get("host") or "").strip()
    port_value = str(smtp_config.get("port") or "587").strip()
    username = (smtp_config.get("username") or "").strip()
    password = smtp_config.get("password") or ""
    use_tls = bool(smtp_config.get("use_tls", True))

    if not host:
        return {
            "sent": False,
            "delivery_status": "prepared",
            "delivery_message": "Email template prepared. Add SMTP host and credentials to send mail.",
        }

    try:
        port = int(port_value)
    except ValueError:
        return {
            "sent": False,
            "delivery_status": "failed",
            "delivery_message": "SMTP port is invalid. Update the email configuration and try again.",
        }

    if has_app_context() and current_app.testing:
        return {
            "sent": True,
            "delivery_status": "simulated",
            "delivery_message": "Email send simulated in testing mode.",
        }

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = from_email
    message["To"] = ", ".join(recipients)
    message.attach(MIMEText(text_body, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP(host, port, timeout=8) as server:
            server.ehlo()
            if use_tls:
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if username or password:
                server.login(username, password)
            server.sendmail(from_email, recipients, message.as_string())
    except Exception as exc:
        return {
            "sent": False,
            "delivery_status": "failed",
            "delivery_message": f"SMTP send failed: {exc}",
        }

    return {
        "sent": True,
        "delivery_status": "sent",
        "delivery_message": f"Email sent to {len(recipients)} recipient(s).",
    }


def _build_recipient_list(preferences: Dict, employees: List[Dict]) -> List[str]:
    recipients: List[str] = []

    if preferences.get("notify_manager"):
        recipients.extend(_parse_recipients(preferences.get("recipients_value", "")))

    if preferences.get("notify_employee"):
        recipients.extend(_employee_email(employee) for employee in employees)

    return sorted(dict.fromkeys(recipient for recipient in recipients if recipient))


def _parse_recipients(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _employee_email(employee: Dict) -> str:
    normalized_name = employee["name"].lower().replace("'", "")
    local_part = ".".join(normalized_name.split())
    return f"{local_part}@company.com"


def _get_manager_ids(employee_ids: List[str]) -> List[Dict[str, str]]:
    """Return manager info (ID and email) for the given employees."""
    manager_info = {
        "MGR-001": {"id": "MGR-001", "name": "John Smith", "email": "john.smith@ups.com"},
        "MGR-002": {"id": "MGR-002", "name": "Lisa Johnson", "email": "lisa.johnson@ups.com"},
        "MGR-003": {"id": "MGR-003", "name": "Robert Davis", "email": "robert.davis@ups.com"},
    }
    employee_manager_map = {
        "EMP-001": "MGR-001",
        "EMP-002": "MGR-001",
        "EMP-003": "MGR-001",
        "EMP-004": "MGR-002",
        "EMP-005": "MGR-002",
        "EMP-006": "MGR-002",
        "EMP-007": "MGR-003",
        "EMP-008": "MGR-003",
    }
    managers = {}
    for emp_id in employee_ids:
        mgr_id = employee_manager_map.get(emp_id, "MGR-001")
        if mgr_id not in managers:
            managers[mgr_id] = manager_info[mgr_id]
    return list(managers.values())


def _summarize_employee_names(names: List[str]) -> str:
    if not names:
        return ""
    preview = names[:4]
    if len(names) <= 4:
        return ", ".join(preview)
    return f"{', '.join(preview)} and {len(names) - 4} more"


def _mock_discrepancies(employee_ids: List[str] | None = None) -> List[Dict]:
    records = [
        LeaveRecord("EMP-002", "2026-08-18", "Annual", 1.0, "ITAS"),
        LeaveRecord("EMP-002", "2026-08-18", "Sick", 1.0, "E-Leave"),
        LeaveRecord("EMP-006", "2026-08-11", "Annual", 1.0, "ITAS"),
        LeaveRecord("EMP-003", "2026-08-05", "Casual", 0.5, "ITAS"),
        LeaveRecord("EMP-003", "2026-08-05", "Casual", 1.0, "E-Leave"),
    ]

    mismatches = find_discrepancies(records)
    solutions = {
        "leave_type_mismatch": "Update leave type in E-Leave or ITAS to match the correct record.",
        "duration_mismatch": "Verify leave duration and update the incorrect entry in the respective system.",
        "missing_entry": "Add the missing leave entry to the other system to complete synchronization.",
    }
    serialized = [
        {
            "employee_id": item.employee_id,
            "date": item.date,
            "issue": item.issue,
            "details": item.details,
            "solution": solutions.get(item.issue, "Review and correct the discrepancy manually."),
        }
        for item in mismatches
    ]
    if employee_ids:
        return [item for item in serialized if item["employee_id"] in employee_ids]
    return serialized
