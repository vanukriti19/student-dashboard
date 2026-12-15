"""Independent hand calculation for 20 students.

This module does not import the pipeline grade, rank, or cleaning functions.
It rereads the raw CSVs with the csv module and uses plain loops so the
comparison can catch a shared bug in the pandas pipeline.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PASS_MARK = 40
LOW_ATTENDANCE = Decimal("75.00")
HANDCHECK_IDS = (
    "STU001", "STU002", "STU003", "STU004", "STU011", "STU012", "STU015",
    "STU020", "STU025", "STU030", "STU040", "STU041", "STU053", "STU060",
    "STU080", "STU100", "STU110", "STU125", "STU135", "STU149",
)
COMPARE_FIELDS = (
    "total_marks",
    "percentage",
    "grade",
    "rank_in_class",
    "pass_fail",
    "attendance_pct",
    "low_attendance_flag",
)


def percentage_points(numerator: int, denominator: int) -> Decimal:
    """Half-up percentage to two decimals, copied for an independent check."""
    scaled = numerator * 10000
    quotient, remainder = divmod(scaled, denominator)
    if remainder * 2 >= denominator:
        quotient += 1
    return (Decimal(quotient) / Decimal(100)).quantize(Decimal("0.01"))


def grade_for(percentage: Decimal) -> str:
    """Grade bands duplicated here on purpose."""
    if percentage >= 90:
        return "A+"
    if percentage >= 80:
        return "A"
    if percentage >= 70:
        return "B+"
    if percentage >= 60:
        return "B"
    if percentage >= 50:
        return "C"
    if percentage >= 40:
        return "D"
    return "F"


def clean_name(value: str) -> str:
    """Trim and title-case a raw name."""
    return " ".join(value.split()).title()


def clean_gender(value: str) -> str:
    """Normalise a raw gender code."""
    token = value.strip().upper()
    if token in {"M", "MALE"}:
        return "M"
    if token in {"F", "FEMALE"}:
        return "F"
    raise ValueError(f"Bad gender {value!r}")


def read_csv(path: Path) -> list[dict[str, str]]:
    """Read a CSV, keeping blank cells as empty strings."""
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def manual_results(raw_dir: Path) -> tuple[dict[str, dict[str, object]], dict[str, list[int]]]:
    """Rebuild every student result from the raw files with loops only."""
    students = read_csv(raw_dir / "students.csv")
    subjects = read_csv(raw_dir / "subjects.csv")
    marks = read_csv(raw_dir / "marks.csv")
    attendance = read_csv(raw_dir / "attendance.csv")

    max_marks: dict[str, int] = {}
    for subject in subjects:
        max_marks[subject["subject_id"]] = int(subject["max_marks"])

    people: dict[str, dict[str, object]] = {}
    for student in students:
        student_id = student["student_id"]
        if student_id in people:
            continue
        people[student_id] = {
            "student_id": student_id,
            "name": clean_name(student["name"]),
            "class": student["class"].strip(),
            "section": student["section"].strip().upper(),
            "gender": clean_gender(student["gender"]),
        }

    seen_attendance: set[tuple[str, str]] = set()
    attendance_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row in attendance:
        key = (row["student_id"], row["month"])
        if key in seen_attendance:
            continue
        seen_attendance.add(key)
        held = int(row["classes_held"])
        attended = int(row["classes_attended"])
        if held <= 0:
            continue
        if attended < 0:
            attended = 0
        if attended > held:
            attended = held
        attendance_totals[row["student_id"]][0] += attended
        attendance_totals[row["student_id"]][1] += held

    subject_rows: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
    seen_marks: set[tuple[str, str]] = set()
    for row in marks:
        key = (row["student_id"], row["subject_id"])
        if key in seen_marks:
            continue
        seen_marks.add(key)
        token = row["marks_obtained"].strip().upper()
        maximum = max_marks[row["subject_id"]]
        if token in {"", "AB"}:
            subject_rows[row["student_id"]].append((row["subject_id"], 0, 1))
            continue
        numeric = int(Decimal(token))
        if numeric < 0 or numeric > maximum:
            numeric = min(max(numeric, 0), maximum)
        subject_rows[row["student_id"]].append((row["subject_id"], numeric, 0))

    calculated: dict[str, dict[str, object]] = {}
    ranking_rows: list[dict[str, object]] = []
    for student_id, person in people.items():
        entries = subject_rows[student_id]
        total = 0
        maximum = 0
        passed = 0
        for subject_id, obtained, is_absent in entries:
            total += obtained
            maximum += max_marks[subject_id]
            if is_absent == 0 and obtained >= PASS_MARK:
                passed += 1
        percentage = percentage_points(total, maximum)
        attended, held = attendance_totals[student_id]
        attendance_pct = percentage_points(attended, held)
        record = {
            "student_id": student_id,
            "name": person["name"],
            "class": person["class"],
            "section": person["section"],
            "gender": person["gender"],
            "total_marks": str(total),
            "percentage": f"{percentage:.2f}",
            "grade": grade_for(percentage),
            "pass_fail": "Pass" if passed == len(entries) and len(entries) == len(max_marks) else "Fail",
            "attendance_pct": f"{attendance_pct:.2f}",
            "low_attendance_flag": "1" if attendance_pct < LOW_ATTENDANCE else "0",
            "mark_entries": entries,
        }
        calculated[student_id] = record
        ranking_rows.append(
            {
                "student_id": student_id,
                "class": person["class"],
                "total_marks": total,
            }
        )

    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in ranking_rows:
        grouped[str(row["class"])].append(row)
    for group in grouped.values():
        ordered = sorted(group, key=lambda item: (-int(item["total_marks"]), str(item["student_id"])))
        rank = 0
        previous: int | None = None
        for item in ordered:
            total = int(item["total_marks"])
            if previous is None or total != previous:
                rank += 1
                previous = total
            calculated[str(item["student_id"])]["rank_in_class"] = str(rank)
    mark_values = {
        student_id: [obtained for _, obtained, _ in record["mark_entries"]]
        for student_id, record in calculated.items()
    }
    return calculated, mark_values


def load_pipeline(path: Path) -> dict[str, dict[str, str]]:
    """Load pipeline output keyed by student id."""
    rows = read_csv(path)
    return {row["student_id"]: row for row in rows}


def require_cases(manual: dict[str, dict[str, object]]) -> dict[str, int]:
    """Confirm the 20-student sample covers every required edge case."""
    absent = 0
    low = 0
    tied = 0
    failed = 0
    borderline = 0
    totals_by_class: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for student_id in HANDCHECK_IDS:
        record = manual[student_id]
        entries = record["mark_entries"]
        if any(is_absent == 1 for _, _, is_absent in entries):
            absent += 1
        if record["low_attendance_flag"] == "1":
            low += 1
        if record["pass_fail"] == "Fail":
            failed += 1
        percentage = Decimal(str(record["percentage"]))
        mark_hit = any(obtained in {40, 50, 90} for _, obtained, is_absent in entries if is_absent == 0)
        if mark_hit or percentage in {Decimal("40.00"), Decimal("50.00"), Decimal("90.00")}:
            borderline += 1
        totals_by_class[str(record["class"])][str(record["total_marks"])].append(student_id)
    for totals in totals_by_class.values():
        for members in totals.values():
            if len(members) > 1:
                tied += len(members)
    coverage = {
        "absent": absent,
        "low_attendance": low,
        "tied_students_in_sample": tied,
        "failed": failed,
        "borderline": borderline,
    }
    if absent < 2 or low < 2 or tied < 2 or failed < 1 or borderline < 1:
        raise SystemExit(f"Hand-check sample is missing a required case: {coverage}")
    return coverage


def compare(manual: dict[str, dict[str, object]], other: dict[str, dict[str, str]], label: str) -> list[str]:
    """Return human-readable mismatches against another result set."""
    mismatches: list[str] = []
    for student_id in HANDCHECK_IDS:
        left = manual[student_id]
        right = other.get(student_id)
        if right is None:
            mismatches.append(f"{student_id}: missing from {label}")
            continue
        for field in COMPARE_FIELDS:
            if str(left[field]) != str(right[field]):
                mismatches.append(
                    f"{student_id} {field}: manual={left[field]} {label}={right[field]}"
                )
    return mismatches


def write_outputs(
    manual: dict[str, dict[str, object]],
    pipeline: dict[str, dict[str, str]],
    sqlite_rows: dict[str, dict[str, str]] | None,
    pipeline_mismatches: list[str],
    sqlite_mismatches: list[str] | None,
    coverage: dict[str, int],
) -> None:
    """Write the 20-student worksheet and the markdown result."""
    hand_dir = ROOT / "handcheck"
    hand_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "student_id", "name", "class", "section",
        "manual_total", "manual_percentage", "manual_grade", "manual_rank",
        "manual_pass_fail", "manual_attendance_pct", "manual_low_attendance_flag",
        "pipeline_total", "pipeline_percentage", "pipeline_grade", "pipeline_rank",
        "pipeline_pass_fail", "pipeline_attendance_pct", "pipeline_low_attendance_flag",
        "sqlite_total", "sqlite_percentage", "sqlite_grade", "sqlite_rank",
        "sqlite_pass_fail", "sqlite_attendance_pct", "sqlite_low_attendance_flag",
        "match_status",
    ]
    worksheet = hand_dir / "handcheck_20_students.csv"
    with worksheet.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for student_id in HANDCHECK_IDS:
            record = manual[student_id]
            pipe = pipeline[student_id]
            mirror = sqlite_rows.get(student_id, {}) if sqlite_rows else {}
            status = "MATCH"
            if any(line.startswith(student_id) for line in pipeline_mismatches):
                status = "PIPELINE_MISMATCH"
            if sqlite_mismatches and any(line.startswith(student_id) for line in sqlite_mismatches):
                status = "SQLITE_MISMATCH"
            writer.writerow(
                {
                    "student_id": student_id,
                    "name": record["name"],
                    "class": record["class"],
                    "section": record["section"],
                    "manual_total": record["total_marks"],
                    "manual_percentage": record["percentage"],
                    "manual_grade": record["grade"],
                    "manual_rank": record["rank_in_class"],
                    "manual_pass_fail": record["pass_fail"],
                    "manual_attendance_pct": record["attendance_pct"],
                    "manual_low_attendance_flag": record["low_attendance_flag"],
                    "pipeline_total": pipe["total_marks"],
                    "pipeline_percentage": pipe["percentage"],
                    "pipeline_grade": pipe["grade"],
                    "pipeline_rank": pipe["rank_in_class"],
                    "pipeline_pass_fail": pipe["pass_fail"],
                    "pipeline_attendance_pct": pipe["attendance_pct"],
                    "pipeline_low_attendance_flag": pipe["low_attendance_flag"],
                    "sqlite_total": mirror.get("total_marks", ""),
                    "sqlite_percentage": mirror.get("percentage", ""),
                    "sqlite_grade": mirror.get("grade", ""),
                    "sqlite_rank": mirror.get("rank_in_class", ""),
                    "sqlite_pass_fail": mirror.get("pass_fail", ""),
                    "sqlite_attendance_pct": mirror.get("attendance_pct", ""),
                    "sqlite_low_attendance_flag": mirror.get("low_attendance_flag", ""),
                    "match_status": status,
                }
            )

    matched = 20 - len({line.split()[0] for line in pipeline_mismatches})
    lines = [
        "# Hand-check result",
        "",
        "Twenty students were recalculated from `data/raw` with a separate script (`src/handcheck.py`).",
        "That script uses the csv module and loops. It does not call the pipeline functions.",
        "",
        "## Coverage inside the 20",
        "",
        f"- Absent in at least one subject: {coverage['absent']}",
        f"- Low attendance: {coverage['low_attendance']}",
        f"- Students who share a total with another sample student in the same class: {coverage['tied_students_in_sample']}",
        f"- Overall fail: {coverage['failed']}",
        f"- Borderline mark or percentage (40, 50, or 90): {coverage['borderline']}",
        "",
        "## Pipeline comparison",
        "",
    ]
    if not pipeline_mismatches:
        lines.append(f"Pipeline match: {matched}/20.")
        lines.append("")
        lines.append("All 20 students match `data/clean/student_summary.csv` on total, percentage, grade, dense rank, pass/fail, attendance percentage, and the low-attendance flag.")
    else:
        lines.append(f"Pipeline match: {matched}/20.")
        lines.append("")
        lines.append("Mismatches:")
        lines.append("")
        for item in pipeline_mismatches:
            lines.append(f"- {item}")
    lines.append("")
    lines.append("## SQLite mirror of the Oracle procedure")
    lines.append("")
    if sqlite_mismatches is None:
        lines.append("SQLite output was not available when this report was written.")
    elif not sqlite_mismatches:
        lines.append("SQLite match: 20/20 against the same manual figures.")
        lines.append("")
        lines.append("Oracle itself was not executed in this environment. The SQLite script repeats the procedure's cursor-style totals, half-up percentages, grade bands, pass rule, and dense rank.")
    else:
        lines.append("SQLite mismatches:")
        lines.append("")
        for item in sqlite_mismatches:
            lines.append(f"- {item}")
    lines.append("")
    report = ROOT / "reports" / "handcheck_result.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {worksheet}")
    print(f"Wrote {report}")
    print(f"Pipeline match {matched}/20")


def main() -> None:
    """Calculate the sample, compare it, and exit non-zero on a mismatch."""
    manual, _marks = manual_results(ROOT / "data" / "raw")
    coverage = require_cases(manual)
    pipeline = load_pipeline(ROOT / "data" / "clean" / "student_summary.csv")
    pipeline_mismatches = compare(manual, pipeline, "pipeline")
    sqlite_path = ROOT / "reports" / "sqlite_student_result.csv"
    sqlite_rows = load_pipeline(sqlite_path) if sqlite_path.exists() else None
    sqlite_mismatches = compare(manual, sqlite_rows, "sqlite") if sqlite_rows else None
    write_outputs(manual, pipeline, sqlite_rows, pipeline_mismatches, sqlite_mismatches, coverage)
    if pipeline_mismatches or sqlite_mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
