from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from threading import Lock
from typing import Dict, List


@dataclass
class Employee:
    employee_id: str
    name: str
    code: str
    avatar_color: str
    leave_days: List[int]


class DashboardStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._selected_month = "2026-08"
        self._selected_year = 2026
        self._active_environment = "PROD"
        self._search_term = ""
        self._employee_page_size = 20
        self._schedule = {
            "frequency": "Daily",
            "time": "02:00 AM",
            "active": True,
            "save_label": "Save",
            "disable_label": "Disable",
            "helper_text": "Auto-syncs leave data from both applications every day.",
        }
        self._environment_connections = {
            "PROD": {
                "selected_label": "Selected environment: PROD - syncing production data",
                "eleave": {
                    "title": "e-Leave (PROD)",
                    "subtitle": "Leave System",
                    "database": "eleave_prod",
                    "host": "prod.eleave.io:5432",
                    "last_synced": "Jul 13, 2026 02:00 AM",
                    "username": "admin.eleave",
                    "password_mask": "••••••••",
                    "status": "Connected",
                },
                "itas": {
                    "title": "ITAS (PROD)",
                    "subtitle": "ITAS System",
                    "database": "itas_prod",
                    "host": "prod.itas.io:3306",
                    "last_synced": "Jul 13, 2026 02:00 AM",
                    "username": "itas_sync",
                    "password_mask": "••••••••",
                    "status": "Connected",
                },
            },
            "UAT": {
                "selected_label": "Selected environment: UAT - syncing test data",
                "eleave": {
                    "title": "e-Leave (UAT)",
                    "subtitle": "Leave System",
                    "database": "eleave_uat",
                    "host": "uat.eleave.io:5432",
                    "last_synced": "Jul 12, 2026 11:00 PM",
                    "username": "uat.eleave",
                    "password_mask": "••••••••",
                    "status": "Connected",
                },
                "itas": {
                    "title": "ITAS (UAT)",
                    "subtitle": "ITAS System",
                    "database": "itas_uat",
                    "host": "uat.itas.io:3306",
                    "last_synced": "Jul 12, 2026 11:00 PM",
                    "username": "uat_sync",
                    "password_mask": "••••••••",
                    "status": "Connected",
                },
            },
        }
        self._filters = {
            "years": list(range(2025, 2036)),
            "months": [
                {"value": "01", "label": "January"},
                {"value": "02", "label": "February"},
                {"value": "03", "label": "March"},
                {"value": "04", "label": "April"},
                {"value": "05", "label": "May"},
                {"value": "06", "label": "June"},
                {"value": "07", "label": "July"},
                {"value": "08", "label": "August"},
                {"value": "09", "label": "September"},
                {"value": "10", "label": "October"},
                {"value": "11", "label": "November"},
                {"value": "12", "label": "December"},
            ],
            "search_placeholder": "Search Employee...",
            "clear_label": "Clear",
            "load_label": "Load",
        }
        self._notifications = {
            "enabled": True,
            "notify_employee": True,
            "notify_manager": True,
            "notify_employee_help": "Send email to employee when their leave is synced",
            "notify_manager_help": "Send email to manager for sync failures and leave updates",
            "recipients_label": "Admin Recipients",
            "recipients_value": "Admin@ups.com",
            "recipients_help": "Sync emails are delivered only when notifications are enabled and SMTP configuration is complete.",
            "smtp": {
                "from_email": "Admin@ups.com",
                "host": "",
                "port": "587",
                "username": "",
                "password": "",
                "use_tls": True,
            },
        }
        self._employees = self._build_employees()
        self._summary = {
            "total_leaves": 18,
            "pending_sync": 3,
            "success_rate": 98.5,
        }
        self._sync_history = [
            {
                "date_time": "Jul 13, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "42 records",
                "duration": "1.2s",
                "action": "check",
            },
            {
                "date_time": "Jul 12, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "38 records",
                "duration": "0.9s",
                "action": "check",
            },
            {
                "date_time": "Jul 11, 2026 02:00 AM",
                "status": "Failed",
                "records_synced": "0 records",
                "duration": "timeout",
                "action": "retry",
            },
            {
                "date_time": "Jul 10, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "41 records",
                "duration": "1.1s",
                "action": "check",
            },
            {
                "date_time": "Jul 9, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "40 records",
                "duration": "1.0s",
                "action": "check",
            },
        ]

    def get_days(self) -> List[Dict[str, str]]:
        date_obj = datetime.strptime(self._selected_month + "-01", "%Y-%m-%d")
        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        days = []
        cursor = date_obj
        while cursor.month == date_obj.month:
            days.append({"day": cursor.day, "weekday": weekdays[cursor.weekday()]})
            cursor += timedelta(days=1)
        return days

    def get_month_label(self) -> str:
        dt = datetime.strptime(self._selected_month + "-01", "%Y-%m-%d")
        return dt.strftime("%B %Y")

    def get_state(self) -> Dict:
        with self._lock:
            active_environment = self._environment_connections[self._active_environment]
            visible_employees = self._filtered_employees(self._search_term)
            loaded_employees = visible_employees[: self._employee_page_size]
            return {
                "month": self._selected_month,
                "year": self._selected_year,
                "month_value": self._selected_month.split("-")[1],
                "month_label": self.get_month_label(),
                "days": self.get_days(),
                "schedule": dict(self._schedule),
                "active_environment": self._active_environment,
                "environment_modes": ["UAT", "PROD"],
                "environment_connections": active_environment,
                "filters": dict(self._filters),
                "search_term": self._search_term,
                "notifications": deepcopy(self._notifications),
                "employees": [asdict(employee) for employee in loaded_employees],
                "summary": dict(self._summary),
                "sync_history": list(self._sync_history),
                "employee_total": len(self._employees),
                "employee_visible": len(visible_employees),
                "employee_loaded": len(loaded_employees),
                "employee_page_size": self._employee_page_size,
            }

    def _build_employees(self) -> List[Employee]:
        seed_data = [
            ("Marcus", "Miller", "#6B7280"),
            ("Sarah", "Jenkins", "#1F2937"),
            ("David", "Chen", "#7C3AED"),
            ("Elena", "Rodriguez", "#EA580C"),
            ("James", "Wilson", "#0F766E"),
            ("Anita", "Patel", "#2563EB"),
            ("Liam", "O'Brien", "#A16207"),
            ("Sophia", "Kim", "#DC2626"),
            ("Robert", "Vance", "#0EA5E9"),
            ("Chloe", "Dubois", "#9333EA"),
            ("Alexander", "Montgomery", "#6D28D9"),
            ("Isabella", "Fernandez", "#B45309"),
            ("Benjamin", "Thompson", "#0284C7"),
            ("Charlotte", "Anderson", "#BE185D"),
            ("Ethan", "Walker", "#0F766E"),
            ("Amelia", "Nguyen", "#7C2D12"),
            ("Noah", "Khan", "#1D4ED8"),
            ("Mia", "Pereira", "#7E22CE"),
            ("William", "Reynolds", "#0369A1"),
            ("Harper", "Sullivan", "#0D9488"),
        ]
        employees: List[Employee] = []
        for idx in range(1, 81):
            first, last, color = seed_data[(idx - 1) % len(seed_data)]
            employee_id = f"EMP-{idx:03d}"
            name = f"{first} {last}"
            leave_days = [day for day in range(1, 32) if (day + idx) % 9 in (0, 1)]
            employees.append(Employee(employee_id, name, employee_id, color, leave_days))
        return employees

    def _filtered_employees(self, term: str) -> List[Employee]:
        normalized = term.strip().lower()
        if not normalized:
            return list(self._employees)

        normalized_terms = {normalized}
        if normalized.endswith(")") and "(" in normalized:
            name_part, _, id_part = normalized.rpartition("(")
            normalized_terms.add(name_part.strip())
            normalized_terms.add(id_part[:-1].strip())

        return [
            employee
            for employee in self._employees
            if any(
                candidate
                and (
                    candidate in employee.name.lower()
                    or candidate in employee.employee_id.lower()
                )
                for candidate in normalized_terms
            )
        ]

    def get_employee_page(self, offset: int, limit: int, search_term: str = "") -> Dict:
        with self._lock:
            filtered = self._filtered_employees(search_term)
            safe_offset = max(0, int(offset))
            safe_limit = max(1, int(limit))
            rows = filtered[safe_offset : safe_offset + safe_limit]
            return {
                "employees": [asdict(employee) for employee in rows],
                "total": len(filtered),
                "offset": safe_offset,
                "limit": safe_limit,
                "has_more": safe_offset + len(rows) < len(filtered),
            }

    def get_search_suggestions(self, query: str, limit: int = 10) -> List[Dict[str, str]]:
        with self._lock:
            normalized = query.strip().lower()
            if not normalized:
                return []
            suggestions = []
            for employee in self._employees:
                if normalized in employee.name.lower() or normalized in employee.employee_id.lower():
                    suggestions.append({
                        "employee_id": employee.employee_id,
                        "name": employee.name,
                        "code": employee.code,
                    })
                if len(suggestions) >= limit:
                    break
            return suggestions

    def test_connection(self, environment: str | None = None) -> Dict[str, str | bool]:
        with self._lock:
            env = environment or self._active_environment
            if env not in self._environment_connections:
                raise ValueError("Unsupported environment")
            is_success = env == "UAT"
            return {
                "environment": env,
                "success": is_success,
                "message": (
                    f"{env} connection successful. All services are reachable."
                    if is_success
                    else f"{env} connection failed. Please verify host and credentials."
                ),
            }

    def get_notification_preferences(self) -> Dict[str, str | bool]:
        with self._lock:
            return deepcopy(self._notifications)

    def get_active_environment(self) -> str:
        with self._lock:
            return self._active_environment

    def get_employees_for_sync(self, employee_ids: List[str] | None = None) -> List[Dict[str, str]]:
        with self._lock:
            if not employee_ids:
                return [asdict(employee) for employee in self._employees]

            selected = set(employee_ids)
            return [
                asdict(employee)
                for employee in self._employees
                if employee.employee_id in selected
            ]

    def set_month(self, month: str) -> None:
        with self._lock:
            datetime.strptime(month + "-01", "%Y-%m-%d")
            self._selected_month = month
            self._selected_year = int(month.split("-")[0])

    def set_year(self, year: int) -> None:
        with self._lock:
            if year not in self._filters["years"]:
                raise ValueError("Unsupported year")
            month_fragment = self._selected_month.split("-")[1]
            self._selected_year = year
            self._selected_month = f"{year}-{month_fragment}"

    def set_environment(self, environment: str) -> None:
        with self._lock:
            if environment not in self._environment_connections:
                raise ValueError("Unsupported environment")
            self._active_environment = environment

    def set_search_term(self, term: str) -> None:
        with self._lock:
            self._search_term = term.strip()

    def set_schedule(self, run_time: str, active: bool) -> None:
        with self._lock:
            self._schedule["time"] = run_time
            self._schedule["active"] = active

    def set_notification_preferences(
        self,
        *,
        enabled: bool | None = None,
        notify_employee: bool | None = None,
        notify_manager: bool | None = None,
        recipients_value: str | None = None,
        smtp_from_email: str | None = None,
        smtp_host: str | None = None,
        smtp_port: str | None = None,
        smtp_username: str | None = None,
        smtp_password: str | None = None,
        smtp_use_tls: bool | None = None,
    ) -> None:
        with self._lock:
            if enabled is not None:
                self._notifications["enabled"] = enabled
            if notify_employee is not None:
                self._notifications["notify_employee"] = notify_employee
            if notify_manager is not None:
                self._notifications["notify_manager"] = notify_manager
            if recipients_value is not None:
                self._notifications["recipients_value"] = recipients_value
            smtp_config = self._notifications["smtp"]
            if smtp_from_email is not None:
                smtp_config["from_email"] = smtp_from_email.strip()
            if smtp_host is not None:
                smtp_config["host"] = smtp_host.strip()
            if smtp_port is not None:
                smtp_config["port"] = str(smtp_port).strip()
            if smtp_username is not None:
                smtp_config["username"] = smtp_username.strip()
            if smtp_password is not None:
                smtp_config["password"] = smtp_password
            if smtp_use_tls is not None:
                smtp_config["use_tls"] = bool(smtp_use_tls)

    def retry_sync_run(self, index: int) -> Dict:
        with self._lock:
            failed_rows = [i for i, row in enumerate(self._sync_history) if row["action"] == "retry"]
            if index not in failed_rows:
                raise ValueError("Retry not available for this row")
            row = self._sync_history[index]
            row["status"] = "Success"
            row["records_synced"] = "6 records"
            row["duration"] = "0.7s"
            row["action"] = "check"
            self._summary["pending_sync"] = max(0, self._summary["pending_sync"] - 1)
            self._summary["success_rate"] = 99.1
            return row

    def apply_sync(self, selected_ids: List[str]) -> Dict:
        with self._lock:
            touched = 0
            for employee in self._employees:
                if employee.employee_id in selected_ids or not selected_ids:
                    touched += 1

            synced_records = 3 if self._summary["pending_sync"] > 0 else 0
            self._summary["pending_sync"] = max(
                0, self._summary["pending_sync"] - synced_records
            )
            status = "Success" if synced_records > 0 else "Success"
            now = datetime.now().strftime("%b %d, %Y %I:%M %p")
            self._sync_history.insert(
                0,
                {
                    "date_time": now,
                    "status": status,
                    "records_synced": f"{synced_records} records",
                    "duration": "0.8s",
                    "action": "check",
                },
            )
            self._sync_history = self._sync_history[:10]

            return {
                "synced_records": synced_records,
                "employees_touched": touched,
                "pending_sync": self._summary["pending_sync"],
            }


store = DashboardStore()
