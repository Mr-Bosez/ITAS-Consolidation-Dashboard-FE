from __future__ import annotations

from typing import Dict, List

from app.data.mock_data import store
from app.services.reconciliation import LeaveRecord, find_discrepancies


def sync_all() -> Dict:
    result = store.apply_sync([])
    discrepancies = _mock_discrepancies()
    return {
        "result": result,
        "discrepancies": discrepancies,
        "message": "Sync all completed.",
    }


def sync_selected(employee_ids: List[str]) -> Dict:
    result = store.apply_sync(employee_ids)
    discrepancies = _mock_discrepancies(employee_ids)
    return {
        "result": result,
        "discrepancies": discrepancies,
        "message": "Sync selected completed.",
    }


def _mock_discrepancies(employee_ids: List[str] | None = None) -> List[Dict]:
    records = [
        LeaveRecord("EMP-002", "2026-08-18", "Annual", 1.0, "ITAS"),
        LeaveRecord("EMP-002", "2026-08-18", "Sick", 1.0, "E-Leave"),
        LeaveRecord("EMP-006", "2026-08-11", "Annual", 1.0, "ITAS"),
    ]

    mismatches = find_discrepancies(records)
    serialized = [
        {
            "employee_id": item.employee_id,
            "date": item.date,
            "issue": item.issue,
            "details": item.details,
        }
        for item in mismatches
    ]
    if employee_ids:
        return [item for item in serialized if item["employee_id"] in employee_ids]
    return serialized
