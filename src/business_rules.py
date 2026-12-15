"""Business rules for the student performance pipeline.

Hand-check and Oracle scripts intentionally duplicate these rules instead of
importing them, so the comparison stays independent.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Mapping, MutableMapping, Sequence

PASS_MARK = 40
LOW_ATTENDANCE_THRESHOLD = Decimal("75.00")
GRADE_BOUNDS: tuple[tuple[Decimal, str], ...] = (
    (Decimal("90"), "A+"),
    (Decimal("80"), "A"),
    (Decimal("70"), "B+"),
    (Decimal("60"), "B"),
    (Decimal("50"), "C"),
    (Decimal("40"), "D"),
)


def percentage_points(numerator: int, denominator: int) -> Decimal:
    """Return numerator/denominator*100 rounded half-up to 2 decimal places.

    Integer arithmetic matches Oracle ROUND(..., 2) for non-negative values.
    """
    if denominator <= 0:
        raise ValueError("denominator must be positive")
    if numerator < 0:
        raise ValueError("numerator must be non-negative")
    scaled = numerator * 10000
    quotient, remainder = divmod(scaled, denominator)
    if remainder * 2 >= denominator:
        quotient += 1
    return (Decimal(quotient) / Decimal(100)).quantize(Decimal("0.01"))


def grade_for_percentage(percentage: Decimal) -> str:
    """Map a rounded percentage to the academic grade band."""
    for bound, label in GRADE_BOUNDS:
        if percentage >= bound:
            return label
    return "F"


def subject_passed(marks_obtained: int, is_absent: int, pass_mark: int = PASS_MARK) -> bool:
    """A subject is passed only with a numeric mark at or above the pass mark."""
    return is_absent == 0 and marks_obtained >= pass_mark


def dense_rank_within_class(rows: Sequence[MutableMapping[str, object]]) -> None:
    """Assign dense rank by total marks descending inside each class.

    Ties share a rank. The next distinct total receives the next integer rank.
    """
    grouped: dict[object, list[MutableMapping[str, object]]] = {}
    for row in rows:
        grouped.setdefault(row["class"], []).append(row)
    for group in grouped.values():
        ordered = sorted(group, key=lambda row: (-int(row["total_marks"]), str(row["student_id"])))
        rank = 0
        previous: int | None = None
        for row in ordered:
            total = int(row["total_marks"])
            if previous is None or total != previous:
                rank += 1
                previous = total
            row["rank_in_class"] = rank


def tie_flags(rows: Iterable[Mapping[str, object]]) -> dict[str, int]:
    """Return 1 when another student in the same class has the same total."""
    buckets: dict[tuple[object, int], list[str]] = {}
    for row in rows:
        key = (row["class"], int(row["total_marks"]))
        buckets.setdefault(key, []).append(str(row["student_id"]))
    flags: dict[str, int] = {}
    for members in buckets.values():
        flag = 1 if len(members) > 1 else 0
        for student_id in members:
            flags[student_id] = flag
    return flags
