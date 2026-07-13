from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple


@dataclass(frozen=True)
class LeaveRecord:
    employee_id: str
    date: str
    leave_type: str
    duration: float
    source: str


@dataclass(frozen=True)
class Discrepancy:
    employee_id: str
    date: str
    issue: str
    details: str


def _key(record: LeaveRecord) -> Tuple[str, str]:
    return (record.employee_id, record.date)


def find_discrepancies(records: Iterable[LeaveRecord]) -> List[Discrepancy]:
    grouped: Dict[Tuple[str, str], List[LeaveRecord]] = {}
    for record in records:
        grouped.setdefault(_key(record), []).append(record)

    mismatches: List[Discrepancy] = []
    for (employee_id, date), pair in grouped.items():
        if len(pair) == 1:
            only = pair[0]
            mismatches.append(
                Discrepancy(
                    employee_id=employee_id,
                    date=date,
                    issue="missing_entry",
                    details=f"Missing in other system. Present in {only.source}.",
                )
            )
            continue

        left, right = pair[0], pair[1]
        if left.leave_type != right.leave_type:
            mismatches.append(
                Discrepancy(
                    employee_id=employee_id,
                    date=date,
                    issue="leave_type_mismatch",
                    details=(
                        f"Leave type differs: {left.source}={left.leave_type}, "
                        f"{right.source}={right.leave_type}."
                    ),
                )
            )
        if abs(left.duration - right.duration) > 0.01:
            mismatches.append(
                Discrepancy(
                    employee_id=employee_id,
                    date=date,
                    issue="duration_mismatch",
                    details=(
                        f"Duration differs: {left.source}={left.duration}, "
                        f"{right.source}={right.duration}."
                    ),
                )
            )

    return mismatches
