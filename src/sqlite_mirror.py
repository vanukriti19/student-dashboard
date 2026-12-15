"""Mirror the Oracle result procedure in SQLite.

Oracle is not required for this check. The SQL below follows the same rules as
sp_compute_results: cursor-style per student is expressed as grouped aggregates,
percentage uses half-up rounding to two decimals, and rank is DENSE_RANK
within class. The output is compared with student_summary.csv.
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RESULT_SQL = """
WITH mark_totals AS (
    SELECT
        fm.student_id,
        SUM(fm.marks_obtained) AS total_marks,
        SUM(ds.max_marks) AS max_total,
        SUM(CASE WHEN fm.is_absent = 0 AND fm.marks_obtained >= ds.pass_marks THEN 1 ELSE 0 END) AS subjects_passed,
        COUNT(*) AS subjects_count,
        SUM(fm.is_absent) AS absent_subjects
    FROM fact_marks fm
    JOIN dim_subject ds ON ds.subject_id = fm.subject_id
    GROUP BY fm.student_id
),
attendance_totals AS (
    SELECT
        student_id,
        SUM(classes_attended) AS classes_attended,
        SUM(classes_held) AS classes_held
    FROM fact_attendance
    GROUP BY student_id
),
scored AS (
    SELECT
        st.student_id,
        st.student_name AS name,
        st.class_name AS class,
        st.section_name AS section,
        st.gender,
        mt.total_marks,
        mt.max_total,
        CASE
            WHEN (mt.total_marks * 10000) % mt.max_total * 2 >= mt.max_total
            THEN (mt.total_marks * 10000) / mt.max_total + 1
            ELSE (mt.total_marks * 10000) / mt.max_total
        END AS percentage_hundredths,
        CASE
            WHEN at.classes_held = 0 THEN NULL
            WHEN (at.classes_attended * 10000) % at.classes_held * 2 >= at.classes_held
            THEN (at.classes_attended * 10000) / at.classes_held + 1
            ELSE (at.classes_attended * 10000) / at.classes_held
        END AS attendance_hundredths,
        CASE WHEN mt.subjects_passed = mt.subjects_count THEN 'Pass' ELSE 'Fail' END AS pass_fail,
        mt.absent_subjects,
        at.classes_held,
        at.classes_attended
    FROM dim_student st
    JOIN mark_totals mt ON mt.student_id = st.student_id
    JOIN attendance_totals at ON at.student_id = st.student_id
)
SELECT
    student_id,
    name,
    class,
    section,
    gender,
    total_marks,
    max_total,
    percentage_hundredths,
    CASE
        WHEN percentage_hundredths >= 9000 THEN 'A+'
        WHEN percentage_hundredths >= 8000 THEN 'A'
        WHEN percentage_hundredths >= 7000 THEN 'B+'
        WHEN percentage_hundredths >= 6000 THEN 'B'
        WHEN percentage_hundredths >= 5000 THEN 'C'
        WHEN percentage_hundredths >= 4000 THEN 'D'
        ELSE 'F'
    END AS grade,
    pass_fail,
    CAST(DENSE_RANK() OVER (PARTITION BY class ORDER BY total_marks DESC) AS INTEGER) AS rank_in_class,
    classes_held,
    classes_attended,
    attendance_hundredths,
    CASE WHEN attendance_hundredths < 7500 THEN 1 ELSE 0 END AS low_attendance_flag,
    absent_subjects
FROM scored
ORDER BY class, rank_in_class, student_id
"""


def load_csv(
    connection: sqlite3.Connection,
    table: str,
    path: Path,
    csv_columns: list[str],
    sql_columns: list[str] | None = None,
) -> None:
    """Load a clean CSV into a SQLite table, optionally renaming columns."""
    sql_columns = sql_columns or csv_columns
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    placeholders = ", ".join("?" for _ in sql_columns)
    column_sql = ", ".join(sql_columns)
    connection.executemany(
        f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders})",
        [tuple(row[column] for column in csv_columns) for row in rows],
    )


def create_schema(connection: sqlite3.Connection) -> None:
    """Create the star schema with the same checks SQLite can enforce."""
    connection.executescript(
        """
        DROP TABLE IF EXISTS fact_attendance;
        DROP TABLE IF EXISTS fact_marks;
        DROP TABLE IF EXISTS dim_student;
        DROP TABLE IF EXISTS dim_subject;

        CREATE TABLE dim_student (
            student_id TEXT PRIMARY KEY,
            student_name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            section_name TEXT NOT NULL,
            gender TEXT NOT NULL CHECK (gender IN ('M', 'F'))
        );

        CREATE TABLE dim_subject (
            subject_id TEXT PRIMARY KEY,
            subject_name TEXT NOT NULL,
            max_marks INTEGER NOT NULL CHECK (max_marks > 0),
            pass_marks INTEGER NOT NULL
        );

        CREATE TABLE fact_marks (
            student_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            marks_obtained INTEGER NOT NULL CHECK (marks_obtained BETWEEN 0 AND 100),
            is_absent INTEGER NOT NULL CHECK (is_absent IN (0, 1)),
            is_mark_corrected INTEGER NOT NULL CHECK (is_mark_corrected IN (0, 1)),
            raw_marks_value TEXT,
            PRIMARY KEY (student_id, subject_id),
            FOREIGN KEY (student_id) REFERENCES dim_student(student_id),
            FOREIGN KEY (subject_id) REFERENCES dim_subject(subject_id)
        );

        CREATE TABLE fact_attendance (
            student_id TEXT NOT NULL,
            month_key TEXT NOT NULL,
            classes_held INTEGER NOT NULL CHECK (classes_held > 0),
            classes_attended INTEGER NOT NULL CHECK (classes_attended >= 0),
            was_capped INTEGER NOT NULL CHECK (was_capped IN (0, 1)),
            PRIMARY KEY (student_id, month_key),
            FOREIGN KEY (student_id) REFERENCES dim_student(student_id),
            CHECK (classes_attended <= classes_held)
        );
        """
    )


def format_hundredths(value: int) -> str:
    """Format an integer percentage in hundredths as 0.00 text."""
    return f"{value / 100:.2f}"


def main() -> None:
    """Load the clean CSVs, compute results in SQL, and compare them."""
    clean_dir = ROOT / "data" / "clean"
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    create_schema(connection)
    load_csv(
        connection,
        "dim_subject",
        clean_dir / "dim_subject.csv",
        ["subject_id", "subject_name", "max_marks", "pass_marks"],
    )
    load_csv(
        connection,
        "dim_student",
        clean_dir / "dim_student.csv",
        ["student_id", "name", "class", "section", "gender"],
        ["student_id", "student_name", "class_name", "section_name", "gender"],
    )
    load_csv(
        connection,
        "fact_marks",
        clean_dir / "fact_marks.csv",
        ["student_id", "subject_id", "marks_obtained", "is_absent", "is_mark_corrected", "raw_marks_value"],
    )
    load_csv(
        connection,
        "fact_attendance",
        clean_dir / "fact_attendance.csv",
        ["student_id", "month", "classes_held", "classes_attended", "was_capped"],
        ["student_id", "month_key", "classes_held", "classes_attended", "was_capped"],
    )
    cursor = connection.execute(RESULT_SQL)
    columns = [item[0] for item in cursor.description]
    sql_rows = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

    output_path = ROOT / "reports" / "sqlite_student_result.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    export_fields = [
        "student_id", "name", "class", "section", "gender", "total_marks", "max_total",
        "percentage", "grade", "pass_fail", "rank_in_class", "classes_held",
        "classes_attended", "attendance_pct", "low_attendance_flag", "absent_subjects",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=export_fields)
        writer.writeheader()
        for row in sql_rows:
            writer.writerow(
                {
                    "student_id": row["student_id"],
                    "name": row["name"],
                    "class": row["class"],
                    "section": row["section"],
                    "gender": row["gender"],
                    "total_marks": row["total_marks"],
                    "max_total": row["max_total"],
                    "percentage": format_hundredths(int(row["percentage_hundredths"])),
                    "grade": row["grade"],
                    "pass_fail": row["pass_fail"],
                    "rank_in_class": row["rank_in_class"],
                    "classes_held": row["classes_held"],
                    "classes_attended": row["classes_attended"],
                    "attendance_pct": format_hundredths(int(row["attendance_hundredths"])),
                    "low_attendance_flag": row["low_attendance_flag"],
                    "absent_subjects": row["absent_subjects"],
                }
            )

    with (clean_dir / "student_summary.csv").open(newline="", encoding="utf-8") as handle:
        pipeline = {row["student_id"]: row for row in csv.DictReader(handle)}
    fields = [
        "total_marks", "percentage", "grade", "pass_fail", "rank_in_class",
        "attendance_pct", "low_attendance_flag",
    ]
    mismatches: list[str] = []
    with output_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            other = pipeline[row["student_id"]]
            for field in fields:
                if str(row[field]) != str(other[field]):
                    mismatches.append(f"{row['student_id']} {field}: sqlite={row[field]} pipeline={other[field]}")

    report = ROOT / "reports" / "sqlite_mirror_result.md"
    lines = [
        "# SQLite mirror of the Oracle result logic",
        "",
        "Oracle Database was not available in this workspace, so the calculation in `oracle/03_procedures.sql` was mirrored with SQLite aggregates and `DENSE_RANK`.",
        "",
        f"- Students compared: {len(sql_rows)}",
        f"- Mismatches against `student_summary.csv`: {len(mismatches)}",
        "",
    ]
    if mismatches:
        lines.append("Mismatches:")
        lines.append("")
        lines.extend(f"- {item}" for item in mismatches[:50])
    else:
        lines.append("All students match the Python pipeline on total, percentage, grade, pass/fail, dense rank, attendance percentage, and the low-attendance flag.")
    lines.append("")
    lines.append("What was not executed: `sqlplus`, PL/SQL compilation, `DBMS_OUTPUT`, and the Oracle views. Those scripts are written for Oracle 19c / XE and follow this same calculation.")
    lines.append("")
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"SQLite rows={len(sql_rows)} mismatches={len(mismatches)}")
    print(f"Wrote {output_path}")
    print(f"Wrote {report}")
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
