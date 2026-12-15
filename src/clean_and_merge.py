"""Clean raw student extracts and publish the dashboard star schema.

Reads data/raw, writes data/clean, copies the same files to powerbi/data,
and writes the data-quality report plus topper and low-attendance lists.
"""

from __future__ import annotations

import logging
import shutil
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from business_rules import (  # noqa: E402
    LOW_ATTENDANCE_THRESHOLD,
    PASS_MARK,
    dense_rank_within_class,
    grade_for_percentage,
    percentage_points,
    subject_passed,
    tie_flags,
)

LOGGER = logging.getLogger("clean_and_merge")
EXPECTED_MONTHS = (
    "2025-04",
    "2025-05",
    "2025-06",
    "2025-07",
    "2025-08",
    "2025-09",
    "2025-10",
    "2025-11",
)


def setup_logging() -> None:
    """Log each cleaning action to the console and logs/pipeline.log."""
    log_dir = ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "pipeline.log", mode="w", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
        force=True,
    )


def load_raw(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Load the four source extracts as strings so blank marks stay blank."""
    frames = {
        name: pd.read_csv(raw_dir / f"{name}.csv", dtype=str, keep_default_na=False)
        for name in ("students", "subjects", "marks", "attendance")
    }
    for name, frame in frames.items():
        LOGGER.info("Loaded raw %s: %s rows, %s columns", name, len(frame), list(frame.columns))
    return frames


def normalize_person_name(value: str) -> str:
    """Trim, collapse whitespace, and title-case a person name."""
    return " ".join(value.split()).title()


def normalize_gender(value: str) -> str:
    """Map noisy gender codes onto M or F."""
    token = value.strip().upper()
    if token in {"M", "MALE"}:
        return "M"
    if token in {"F", "FEMALE"}:
        return "F"
    raise ValueError(f"Unrecognised gender value: {value!r}")


def clean_students(students: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Standardise student attributes and drop duplicate ids."""
    working = students.copy()
    before = len(working)
    working["name_clean"] = working["name"].map(normalize_person_name)
    renamed = int((working["name"] != working["name_clean"]).sum())
    working["gender_clean"] = working["gender"].map(normalize_gender)
    regendered = int((working["gender"] != working["gender_clean"]).sum())
    working["class"] = working["class"].str.strip()
    working["section"] = working["section"].str.strip().str.upper()
    duplicate_rows = int(working["student_id"].duplicated().sum())
    if duplicate_rows:
        LOGGER.info("Removed %s duplicate student rows, keeping the first id", duplicate_rows)
    working = working.drop_duplicates(subset=["student_id"], keep="first")
    cleaned = working[["student_id", "name_clean", "class", "section", "gender_clean"]].rename(
        columns={"name_clean": "name", "gender_clean": "gender"}
    )
    cleaned = cleaned.sort_values("student_id").reset_index(drop=True)
    LOGGER.info("Normalised %s names and %s gender codes", renamed, regendered)
    stats = {
        "rows_before": before,
        "rows_after": len(cleaned),
        "names_normalised": renamed,
        "genders_normalised": regendered,
        "duplicate_rows_removed": duplicate_rows,
    }
    return cleaned, stats


def clean_subjects(subjects: pd.DataFrame) -> pd.DataFrame:
    """Type subject attributes and attach the pass mark."""
    cleaned = subjects.copy()
    cleaned["subject_name"] = cleaned["subject_name"].map(lambda value: " ".join(value.split()).title())
    cleaned["max_marks"] = cleaned["max_marks"].astype(int)
    cleaned["pass_marks"] = PASS_MARK
    cleaned = cleaned.sort_values("subject_id").reset_index(drop=True)
    LOGGER.info("Prepared %s subjects with pass mark %s", len(cleaned), PASS_MARK)
    return cleaned


def clean_marks(
    marks: pd.DataFrame,
    subjects: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Resolve absent codes, clip out-of-range marks, and drop duplicate sittings.

    The first row for a student and subject is kept. Later duplicates are rejected.
    """
    before = len(marks)
    max_by_subject = dict(zip(subjects["subject_id"], subjects["max_marks"], strict=True))
    working = marks.copy()
    duplicate_mask = working.duplicated(subset=["student_id", "subject_id"], keep="first")
    duplicates_removed = int(duplicate_mask.sum())
    for row in working.loc[duplicate_mask].itertuples(index=False):
        LOGGER.info(
            "Dropped duplicate mark row student=%s subject=%s value=%r",
            row.student_id,
            row.subject_id,
            row.marks_obtained,
        )
    working = working.loc[~duplicate_mask].copy()

    parsed_marks: list[int] = []
    absent_flags: list[int] = []
    corrected_flags: list[int] = []
    raw_values: list[str] = []
    absent_count = 0
    corrected_count = 0
    for row in working.itertuples(index=False):
        raw = "" if row.marks_obtained is None else str(row.marks_obtained)
        raw_values.append(raw)
        token = raw.strip().upper()
        maximum = int(max_by_subject[row.subject_id])
        if token in {"", "AB"}:
            parsed_marks.append(0)
            absent_flags.append(1)
            corrected_flags.append(0)
            absent_count += 1
            LOGGER.info(
                "Absent mark student=%s subject=%s raw=%r stored as 0 and is_absent=1",
                row.student_id,
                row.subject_id,
                raw,
            )
            continue
        numeric = int(Decimal(token))
        corrected = 0
        if numeric < 0 or numeric > maximum:
            clipped = min(max(numeric, 0), maximum)
            LOGGER.info(
                "Clipped out-of-range mark student=%s subject=%s raw=%s stored=%s",
                row.student_id,
                row.subject_id,
                numeric,
                clipped,
            )
            numeric = clipped
            corrected = 1
            corrected_count += 1
        parsed_marks.append(numeric)
        absent_flags.append(0)
        corrected_flags.append(corrected)

    working["marks_obtained"] = parsed_marks
    working["is_absent"] = absent_flags
    working["is_mark_corrected"] = corrected_flags
    working["raw_marks_value"] = raw_values
    working = working.sort_values(["student_id", "subject_id"]).reset_index(drop=True)
    LOGGER.info(
        "Marks cleaned: rows %s -> %s, absent=%s, out_of_range_fixed=%s, duplicates_removed=%s",
        before,
        len(working),
        absent_count,
        corrected_count,
        duplicates_removed,
    )
    stats = {
        "rows_before": before,
        "rows_after": len(working),
        "duplicates_removed": duplicates_removed,
        "absent_count": absent_count,
        "out_of_range_fixed": corrected_count,
    }
    return working, stats


def clean_attendance(attendance: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Drop invalid attendance keys and cap classes attended at classes held."""
    before = len(attendance)
    working = attendance.copy()
    working["classes_held"] = working["classes_held"].astype(int)
    working["classes_attended"] = working["classes_attended"].astype(int)
    invalid_held = working["classes_held"] <= 0
    if int(invalid_held.sum()):
        LOGGER.info("Dropped %s attendance rows with classes_held <= 0", int(invalid_held.sum()))
    working = working.loc[~invalid_held].copy()
    negative = working["classes_attended"] < 0
    if int(negative.sum()):
        LOGGER.info("Raised %s negative classes_attended values to 0", int(negative.sum()))
        working.loc[negative, "classes_attended"] = 0
    duplicate_mask = working.duplicated(subset=["student_id", "month"], keep="first")
    duplicates_removed = int(duplicate_mask.sum())
    if duplicates_removed:
        LOGGER.info("Removed %s duplicate attendance rows", duplicates_removed)
    working = working.loc[~duplicate_mask].copy()
    over = working["classes_attended"] > working["classes_held"]
    capped = int(over.sum())
    for row in working.loc[over].itertuples(index=False):
        LOGGER.info(
            "Capped attendance student=%s month=%s attended=%s held=%s",
            row.student_id,
            row.month,
            row.classes_attended,
            row.classes_held,
        )
    working["was_capped"] = over.astype(int)
    working.loc[over, "classes_attended"] = working.loc[over, "classes_held"]
    working = working.sort_values(["student_id", "month"]).reset_index(drop=True)
    LOGGER.info("Attendance cleaned: rows %s -> %s, capped=%s", before, len(working), capped)
    stats = {
        "rows_before": before,
        "rows_after": len(working),
        "duplicates_removed": duplicates_removed,
        "capped_rows": capped,
        "negative_attended_fixed": int(negative.sum()),
        "invalid_held_dropped": int(invalid_held.sum()),
    }
    return working, stats


def build_summary(
    students: pd.DataFrame,
    subjects: pd.DataFrame,
    marks: pd.DataFrame,
    attendance: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute totals, grades, dense ranks, and attendance flags."""
    max_by_subject = dict(zip(subjects["subject_id"], subjects["max_marks"].astype(int), strict=True))
    mark_rows = marks.to_dict(orient="records")
    by_student: dict[str, list[dict[str, Any]]] = {}
    for row in mark_rows:
        by_student.setdefault(row["student_id"], []).append(row)

    attendance_rows = attendance.to_dict(orient="records")
    attendance_by_student: dict[str, list[dict[str, Any]]] = {}
    for row in attendance_rows:
        attendance_by_student.setdefault(row["student_id"], []).append(row)

    expected_months = set(EXPECTED_MONTHS)
    missing_slots = 0
    summary_rows: list[dict[str, Any]] = []
    for student in students.to_dict(orient="records"):
        student_id = student["student_id"]
        subject_rows = by_student.get(student_id, [])
        if len(subject_rows) != len(max_by_subject):
            raise ValueError(f"{student_id} has {len(subject_rows)} subject rows, expected {len(max_by_subject)}")
        total = 0
        maximum = 0
        passed = 0
        absent_subjects = 0
        for subject_row in subject_rows:
            obtained = int(subject_row["marks_obtained"])
            is_absent = int(subject_row["is_absent"])
            total += obtained
            maximum += int(max_by_subject[subject_row["subject_id"]])
            absent_subjects += is_absent
            if subject_passed(obtained, is_absent):
                passed += 1
        percentage = percentage_points(total, maximum)
        present_rows = attendance_by_student.get(student_id, [])
        months_recorded = {row["month"] for row in present_rows}
        missing_slots += len(expected_months - months_recorded)
        classes_held = sum(int(row["classes_held"]) for row in present_rows)
        classes_attended = sum(int(row["classes_attended"]) for row in present_rows)
        if classes_held <= 0:
            raise ValueError(f"{student_id} has no classes held")
        attendance_pct = percentage_points(classes_attended, classes_held)
        low_flag = 1 if attendance_pct < LOW_ATTENDANCE_THRESHOLD else 0
        summary_rows.append(
            {
                "student_id": student_id,
                "name": student["name"],
                "class": student["class"],
                "section": student["section"],
                "gender": student["gender"],
                "total_marks": total,
                "max_total": maximum,
                "percentage": f"{percentage:.2f}",
                "grade": grade_for_percentage(percentage),
                "subjects_count": len(subject_rows),
                "subjects_passed": passed,
                "subjects_failed": len(subject_rows) - passed,
                "absent_subjects": absent_subjects,
                "pass_fail": "Pass" if passed == len(subject_rows) else "Fail",
                "classes_held": classes_held,
                "classes_attended": classes_attended,
                "months_recorded": len(months_recorded),
                "attendance_pct": f"{attendance_pct:.2f}",
                "low_attendance_flag": low_flag,
            }
        )

    dense_rank_within_class(summary_rows)
    flags = tie_flags(summary_rows)
    for row in summary_rows:
        row["tie_flag"] = flags[row["student_id"]]
    summary = pd.DataFrame(summary_rows).sort_values(["class", "rank_in_class", "student_id"]).reset_index(drop=True)
    tie_groups = (
        summary.loc[summary["tie_flag"] == 1, ["class", "total_marks"]]
        .drop_duplicates()
        .shape[0]
    )
    low_count = int(summary["low_attendance_flag"].sum())
    pass_count = int((summary["pass_fail"] == "Pass").sum())
    LOGGER.info(
        "Summary built: students=%s pass=%s low_attendance=%s tie_groups=%s missing_month_slots=%s",
        len(summary),
        pass_count,
        low_count,
        tie_groups,
        missing_slots,
    )
    stats = {
        "missing_month_slots": missing_slots,
        "expected_month_slots": len(students) * len(EXPECTED_MONTHS),
        "tie_groups": int(tie_groups),
        "tied_students": int((summary["tie_flag"] == 1).sum()),
        "low_attendance_count": low_count,
        "pass_count": pass_count,
        "fail_count": len(summary) - pass_count,
    }
    return summary, stats


def null_counts(frame: pd.DataFrame) -> dict[str, int]:
    """Count empty strings and pandas nulls per column."""
    counts = {}
    for column in frame.columns:
        series = frame[column]
        empty = series.astype(str).str.strip().eq("").sum()
        counts[column] = int(series.isna().sum() + empty)
    return counts


def write_frame(frame: pd.DataFrame, path: Path) -> None:
    """Write a CSV without the pandas index."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def publish(frames: dict[str, pd.DataFrame]) -> None:
    """Write the clean schema and copy it into the Power BI folder."""
    clean_dir = ROOT / "data" / "clean"
    powerbi_dir = ROOT / "powerbi" / "data"
    for name, frame in frames.items():
        write_frame(frame, clean_dir / f"{name}.csv")
        LOGGER.info("Wrote %s (%s rows)", clean_dir / f"{name}.csv", len(frame))
    powerbi_dir.mkdir(parents=True, exist_ok=True)
    for source in clean_dir.glob("*.csv"):
        shutil.copy2(source, powerbi_dir / source.name)
    LOGGER.info("Copied clean CSVs to %s", powerbi_dir)


def write_lists(summary: pd.DataFrame, marks: pd.DataFrame) -> None:
    """Write the low-attendance list and the class/section topper list."""
    output_dir = ROOT / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    low = summary.loc[summary["low_attendance_flag"] == 1, [
        "student_id", "name", "class", "section", "attendance_pct",
        "classes_held", "classes_attended", "percentage", "pass_fail",
    ]].sort_values(["attendance_pct", "student_id"])
    write_frame(low, output_dir / "low_attendance_list.csv")

    section_max = summary.groupby(["class", "section"])["total_marks"].transform("max")
    class_max = summary.groupby("class")["total_marks"].transform("max")
    section_top = summary.loc[summary["total_marks"] == section_max].copy()
    section_top["topper_level"] = "section"
    class_top = summary.loc[summary["total_marks"] == class_max].copy()
    class_top["topper_level"] = "class"
    toppers = pd.concat([class_top, section_top], ignore_index=True)
    toppers = toppers[[
        "topper_level", "class", "section", "student_id", "name",
        "total_marks", "percentage", "grade", "rank_in_class", "tie_flag",
    ]].sort_values(["topper_level", "class", "section", "student_id"])
    write_frame(toppers, output_dir / "toppers.csv")
    LOGGER.info("Low-attendance list: %s students. Topper rows: %s", len(low), len(toppers))
    _ = marks


def markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    """Render a small Markdown table."""
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def write_quality_report(
    raw_frames: dict[str, pd.DataFrame],
    clean_frames: dict[str, pd.DataFrame],
    student_stats: dict[str, Any],
    mark_stats: dict[str, Any],
    attendance_stats: dict[str, Any],
    summary_stats: dict[str, Any],
) -> None:
    """Write reports/data_quality_report.md from the counters gathered above."""
    summary = clean_frames["student_summary"]
    grade_counts = summary["grade"].value_counts().sort_index()
    tie_rows = (
        summary.loc[summary["tie_flag"] == 1, ["class", "total_marks", "student_id", "rank_in_class"]]
        .sort_values(["class", "total_marks", "student_id"], ascending=[True, False, True])
    )
    lines = [
        "# Data quality report",
        "",
        "Produced by `src/clean_and_merge.py` from the seed-42 raw extracts.",
        "Counts below are computed from the frames in memory during that run.",
        "",
        "## Row counts",
        "",
        markdown_table(
            ["Table", "Raw rows", "Clean rows"],
            [
                ["students / dim_student", student_stats["rows_before"], student_stats["rows_after"]],
                ["subjects / dim_subject", len(raw_frames["subjects"]), len(clean_frames["dim_subject"])],
                ["marks / fact_marks", mark_stats["rows_before"], mark_stats["rows_after"]],
                ["attendance / fact_attendance", attendance_stats["rows_before"], attendance_stats["rows_after"]],
                ["student_summary", "n/a", len(summary)],
            ],
        ),
        "",
        "## Cleaning actions",
        "",
        markdown_table(
            ["Action", "Count"],
            [
                ["Names normalised (trim / title case)", student_stats["names_normalised"]],
                ["Gender codes normalised", student_stats["genders_normalised"]],
                ["Duplicate student rows removed", student_stats["duplicate_rows_removed"]],
                ["Duplicate mark rows removed", mark_stats["duplicates_removed"]],
                ["Absent marks (AB or blank) stored as 0", mark_stats["absent_count"]],
                ["Out-of-range marks clipped to 0..max", mark_stats["out_of_range_fixed"]],
                ["Duplicate attendance rows removed", attendance_stats["duplicates_removed"]],
                ["Attendance rows capped at classes held", attendance_stats["capped_rows"]],
                ["Negative classes_attended raised to 0", attendance_stats["negative_attended_fixed"]],
                ["Attendance rows dropped for classes_held <= 0", attendance_stats["invalid_held_dropped"]],
                ["Missing student-month slots (not imputed)", summary_stats["missing_month_slots"]],
                ["Expected student-month slots", summary_stats["expected_month_slots"]],
            ],
        ),
        "",
        "## Result checks",
        "",
        markdown_table(
            ["Check", "Value"],
            [
                ["Students", len(summary)],
                ["Overall pass", summary_stats["pass_count"]],
                ["Overall fail", summary_stats["fail_count"]],
                ["Pass rate %", f"{(100 * summary_stats['pass_count'] / len(summary)):.2f}"],
                ["Low attendance (below 75%)", summary_stats["low_attendance_count"]],
                ["Tie groups (same class and total)", summary_stats["tie_groups"]],
                ["Students sharing a tied total", summary_stats["tied_students"]],
            ],
        ),
        "",
        "## Grade distribution",
        "",
        markdown_table(
            ["Grade", "Students"],
            [[grade, int(count)] for grade, count in grade_counts.items()],
        ),
        "",
        "## Ties",
        "",
        markdown_table(
            ["Class", "Total marks", "Rank", "Student"],
            [
                [row["class"], row["total_marks"], row["rank_in_class"], row["student_id"]]
                for row in tie_rows.to_dict(orient="records")
            ],
        ),
        "",
        "## Nulls in clean tables",
        "",
    ]
    for name, frame in clean_frames.items():
        counts = null_counts(frame)
        interesting = [(column, count) for column, count in counts.items() if count]
        lines.append(f"### {name}")
        lines.append("")
        if not interesting:
            lines.append("No nulls or blank values.")
        else:
            lines.append(markdown_table(["Column", "Null or blank"], interesting))
        lines.append("")
    lines.extend(
        [
            "## Rules applied",
            "",
            "- Absent (`AB` or blank) becomes 0 marks, `is_absent=1`, and that subject is not a pass.",
            "- Marks below 0 or above the subject maximum are clipped and flagged `is_mark_corrected=1`.",
            "- Duplicate mark keys keep the first row.",
            "- `classes_attended` greater than `classes_held` is capped and flagged `was_capped=1`.",
            "- Missing months are left missing. Attendance uses recorded months only.",
            "- Percentage and attendance percentage use half-up rounding to 2 decimal places.",
            "- Rank is dense within class on total marks. Ties share the rank.",
            "- Low attendance is attendance percentage below 75.00.",
            "",
        ]
    )
    report_path = ROOT / "reports" / "data_quality_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    LOGGER.info("Wrote %s", report_path)


def main() -> None:
    """Run the cleaning pipeline end to end."""
    setup_logging()
    raw_dir = ROOT / "data" / "raw"
    raw_frames = load_raw(raw_dir)
    students, student_stats = clean_students(raw_frames["students"])
    subjects = clean_subjects(raw_frames["subjects"])
    marks, mark_stats = clean_marks(raw_frames["marks"], subjects)
    attendance, attendance_stats = clean_attendance(raw_frames["attendance"])
    summary, summary_stats = build_summary(students, subjects, marks, attendance)
    frames = {
        "dim_student": students,
        "dim_subject": subjects,
        "fact_marks": marks,
        "fact_attendance": attendance,
        "student_summary": summary,
    }
    publish(frames)
    write_lists(summary, marks)
    write_quality_report(raw_frames, frames, student_stats, mark_stats, attendance_stats, summary_stats)


if __name__ == "__main__":
    main()
