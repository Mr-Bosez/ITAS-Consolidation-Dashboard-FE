from __future__ import annotations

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
        self._schedule = {"time": "02:00 AM", "active": True}
        self._employees: List[Employee] = [
            Employee(
                "EMP-001", "Marcus Miller", "EMP-001", "#6B7280", [5, 6, 7, 24, 25]
            ),
            Employee("EMP-002", "Sarah Jenkins", "EMP-002", "#1F2937", [18, 19, 20]),
            Employee("EMP-003", "David Chen", "EMP-003", "#7C3AED", [3, 4, 5, 6, 7, 8]),
            Employee("EMP-004", "Elena Rodriguez", "EMP-004", "#EA580C", []),
            Employee("EMP-005", "James Wilson", "EMP-005", "#0F766E", [28]),
            Employee("EMP-006", "Anita Patel", "EMP-006", "#2563EB", [11, 12]),
            Employee("EMP-007", "Liam O'Brien", "EMP-007", "#A16207", []),
            Employee("EMP-008", "Sophia Kim", "EMP-008", "#DC2626", []),
            Employee("EMP-009", "Robert Vance", "EMP-009", "#0EA5E9", []),
            Employee("EMP-010", "Chloe Dubois", "EMP-010", "#9333EA", []),
        ]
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
            },
            {
                "date_time": "Jul 12, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "38 records",
                "duration": "0.9s",
            },
            {
                "date_time": "Jul 11, 2026 02:00 AM",
                "status": "Failed",
                "records_synced": "0 records",
                "duration": "timeout",
            },
            {
                "date_time": "Jul 10, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "41 records",
                "duration": "1.1s",
            },
            {
                "date_time": "Jul 9, 2026 02:00 AM",
                "status": "Success",
                "records_synced": "40 records",
                "duration": "1.0s",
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
            return {
                "month": self._selected_month,
                "month_label": self.get_month_label(),
                "days": self.get_days(),
                "schedule": dict(self._schedule),
                "employees": [asdict(employee) for employee in self._employees],
                "summary": dict(self._summary),
                "sync_history": list(self._sync_history),
                "employee_total": 42,
                "employee_visible": len(self._employees),
            }

    def set_month(self, month: str) -> None:
        with self._lock:
            datetime.strptime(month + "-01", "%Y-%m-%d")
            self._selected_month = month

    def set_schedule(self, run_time: str, active: bool) -> None:
        with self._lock:
            self._schedule["time"] = run_time
            self._schedule["active"] = active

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
                },
            )
            self._sync_history = self._sync_history[:10]

            return {
                "synced_records": synced_records,
                "employees_touched": touched,
                "pending_sync": self._summary["pending_sync"],
            }


store = DashboardStore()
