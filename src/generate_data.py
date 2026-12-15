"""Generate seeded synthetic student, marks, and attendance files.

Seed 42. Dirty values and edge cases are deliberate and reversible by the
cleaning rules documented in docs/problem_statement_kpis.md, except missing
attendance months, which are genuinely absent from the extract.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from business_rules import percentage_points  # noqa: E402

SEED = 42
CLASSES = ("10", "11", "12")
SECTIONS = ("A", "B", "C", "D", "E")
STUDENTS_PER_SECTION = 10
MONTHS = (
    "2025-04",
    "2025-05",
    "2025-06",
    "2025-07",
    "2025-08",
    "2025-09",
    "2025-10",
    "2025-11",
)
SUBJECTS = (
    ("SUB01", "Mathematics", 100),
    ("SUB02", "Science", 100),
    ("SUB03", "English", 100),
    ("SUB04", "Social Studies", 100),
    ("SUB05", "Hindi", 100),
    ("SUB06", "Computer Science", 100),
)
SUBJECT_IDS = tuple(row[0] for row in SUBJECTS)

# Students whose clean marks must survive generation unchanged.
PROTECTED_MARKS: dict[str, dict[str, int]] = {
    # Tie for section A (and class 10) topper.
    "STU001": {"SUB01": 96, "SUB02": 95, "SUB03": 94, "SUB04": 93, "SUB05": 92, "SUB06": 91},
    "STU002": {"SUB01": 96, "SUB02": 95, "SUB03": 94, "SUB04": 93, "SUB05": 92, "SUB06": 91},
    # Second class-10 tie, mid-table.
    "STU011": {"SUB01": 70, "SUB02": 70, "SUB03": 70, "SUB04": 70, "SUB05": 70, "SUB06": 70},
    "STU012": {"SUB01": 70, "SUB02": 70, "SUB03": 70, "SUB04": 70, "SUB05": 70, "SUB06": 70},
    # Third tie, class 11.
    "STU051": {"SUB01": 80, "SUB02": 82, "SUB03": 78, "SUB04": 80, "SUB05": 81, "SUB06": 79},
    "STU052": {"SUB01": 80, "SUB02": 82, "SUB03": 78, "SUB04": 80, "SUB05": 81, "SUB06": 79},
    # Absent in one subject. Remaining marks are numeric.
    "STU003": {"SUB01": 0, "SUB02": 55, "SUB03": 60, "SUB04": 58, "SUB05": 62, "SUB06": 57},
    "STU020": {"SUB01": 70, "SUB02": 72, "SUB03": 0, "SUB04": 68, "SUB05": 65, "SUB06": 71},
    # Failed on a scored paper (35), not absent.
    "STU030": {"SUB01": 35, "SUB02": 55, "SUB03": 60, "SUB04": 48, "SUB05": 42, "SUB06": 50},
    # Borderline subject mark of exactly 40 (pass).
    "STU040": {"SUB01": 40, "SUB02": 75, "SUB03": 80, "SUB04": 70, "SUB05": 65, "SUB06": 72},
    # Percentage exactly 90.
    "STU041": {"SUB01": 90, "SUB02": 90, "SUB03": 90, "SUB04": 90, "SUB05": 90, "SUB06": 90},
    # Every subject exactly 50.
    "STU080": {"SUB01": 50, "SUB02": 50, "SUB03": 50, "SUB04": 50, "SUB05": 50, "SUB06": 50},
}
ABSENT_SUBJECT = {"STU003": "SUB01", "STU020": "SUB03"}
LOW_ATTENDANCE_TARGETS = {
    "STU003": 62.0,
    "STU020": 70.0,
    "STU045": 58.0,
    "STU046": 66.0,
    "STU060": 68.5,
    "STU061": 73.0,
    "STU070": 64.0,
    "STU071": 71.5,
    "STU075": 69.0,
    "STU088": 60.0,
    "STU090": 72.5,
    "STU091": 67.0,
    "STU100": 71.0,
    "STU101": 63.0,
    "STU115": 74.0,
    "STU120": 55.0,
    "STU130": 65.5,
    "STU140": 59.5,
}
FIRST_NAMES = (
    "Aarav", "Vivaan", "Aditya", "Arjun", "Reyansh", "Muhammad", "Sai", "Krishna",
    "Ishaan", "Shaurya", "Aanya", "Diya", "Ananya", "Myra", "Sara", "Ira",
    "Aadhya", "Anika", "Navya", "Pari", "Kabir", "Rohan", "Neha", "Pooja",
    "Rahul", "Sneha", "Karan", "Meera", "Vikram", "Lakshmi", "Amit", "Divya",
    "Nikhil", "Priya", "Sanjay", "Kavya", "Manish", "Ritika", "Harsh", "Nisha",
)
LAST_NAMES = (
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Singh", "Gupta",
    "Kapoor", "Joshi", "Mehta", "Das", "Rao", "Pillai", "Chopra", "Bose",
    "Malhotra", "Kulkarni", "Banerjee", "Mukherjee", "Yadav", "Mishra", "Jain",
    "Agarwal", "Choudhary", "Ghosh", "Menon", "Shetty", "Bhat", "Trivedi",
)


def project_paths() -> tuple[Path, Path]:
    """Return the raw data directory, creating it if needed."""
    raw_dir = ROOT / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    return ROOT, raw_dir


def build_students(rng: np.random.Generator) -> list[dict[str, str]]:
    """Create 150 students across 3 classes and 5 sections."""
    names: list[str] = []
    while len(names) < 150:
        candidate = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        if candidate not in names:
            names.append(str(candidate))
    students: list[dict[str, str]] = []
    index = 0
    for class_name in CLASSES:
        for section in SECTIONS:
            for _ in range(STUDENTS_PER_SECTION):
                index += 1
                student_id = f"STU{index:03d}"
                gender = "F" if index % 2 == 0 else "M"
                students.append(
                    {
                        "student_id": student_id,
                        "name": names[index - 1],
                        "class": class_name,
                        "section": section,
                        "gender": gender,
                    }
                )
    return students


def dirty_name(name: str, rng: np.random.Generator) -> str:
    """Apply casing or spacing noise that title-case cleaning can reverse."""
    mode = int(rng.integers(0, 4))
    if mode == 0:
        return f"  {name.lower()}  "
    if mode == 1:
        return f"{name.upper()} "
    if mode == 2:
        parts = name.split()
        mixed = " ".join(part.upper() if i == 0 else part.lower() for i, part in enumerate(parts))
        return f" {mixed} "
    return f"  {name} "


def dirty_gender(gender: str, rng: np.random.Generator) -> str:
    """Apply light gender-code noise."""
    mode = int(rng.integers(0, 3))
    if mode == 0:
        return f" {gender.lower()} "
    if mode == 1:
        return gender.lower()
    return gender


def class_of(student_id: str) -> str:
    """Map a sequential student id back to its class."""
    number = int(student_id[3:])
    if number <= 50:
        return "10"
    if number <= 100:
        return "11"
    return "12"


def section_of(student_id: str) -> str:
    """Map a sequential student id back to its section."""
    number = int(student_id[3:])
    position = (number - 1) % 50
    return SECTIONS[position // STUDENTS_PER_SECTION]


def base_marks(rng: np.random.Generator, students: list[dict[str, str]]) -> dict[tuple[str, str], int]:
    """Draw integer marks, then overwrite the protected profiles."""
    marks: dict[tuple[str, str], int] = {}
    for student in students:
        for subject_id in SUBJECT_IDS:
            drawn = int(np.clip(rng.normal(68, 14), 28, 96))
            marks[(student["student_id"], subject_id)] = drawn
    for student_id, profile in PROTECTED_MARKS.items():
        for subject_id, value in profile.items():
            marks[(student_id, subject_id)] = value
    return marks


def apply_frozen_edge_marks(
    marks: dict[tuple[str, str], int],
    rng: np.random.Generator,
) -> tuple[dict[tuple[str, str], str], set[tuple[str, str]]]:
    """Plant absent codes and out-of-range raw values on non-protected cells.

    Clean numeric values stay aligned with the raw display:
    AB/blank clean to 0, -5 cleans to 0, and 105 cleans to 100.
    """
    protected_students = set(PROTECTED_MARKS)
    candidates = [
        key
        for key in marks
        if key[0] not in protected_students
    ]
    rng.shuffle(candidates)
    raw_override: dict[tuple[str, str], str] = {}
    frozen: set[tuple[str, str]] = set()

    for student_id, subject_id in ABSENT_SUBJECT.items():
        raw_override[(student_id, subject_id)] = "AB" if student_id == "STU003" else ""
        frozen.add((student_id, subject_id))

    extra_absent = candidates[:25]
    for offset, key in enumerate(extra_absent):
        marks[key] = 0
        raw_override[key] = "AB" if offset % 2 == 0 else ""
        frozen.add(key)
    remaining = candidates[25:]

    low_cells = remaining[:4]
    high_cells = remaining[4:8]
    for key in low_cells:
        marks[key] = 0
        raw_override[key] = "-5"
        frozen.add(key)
    for key in high_cells:
        marks[key] = 100
        raw_override[key] = "105"
        frozen.add(key)
    return raw_override, frozen


def student_total(marks: dict[tuple[str, str], int], student_id: str) -> int:
    """Sum the six clean subject marks."""
    return sum(marks[(student_id, subject_id)] for subject_id in SUBJECT_IDS)


def set_total(
    marks: dict[tuple[str, str], int],
    student_id: str,
    target: int,
    frozen: set[tuple[str, str]],
) -> None:
    """Move adjustable subject marks so the student lands on target."""
    current = student_total(marks, student_id)
    diff = target - current
    adjustable = [subject_id for subject_id in SUBJECT_IDS if (student_id, subject_id) not in frozen]
    guard = 0
    while diff != 0:
        guard += 1
        if guard > 800:
            raise RuntimeError(f"Could not retarget {student_id} to total {target}")
        progress = False
        for subject_id in adjustable:
            key = (student_id, subject_id)
            if diff > 0 and marks[key] < 100:
                step = min(diff, 100 - marks[key])
                marks[key] += step
                diff -= step
                progress = True
            elif diff < 0 and marks[key] > 0:
                step = min(-diff, marks[key])
                marks[key] -= step
                diff += step
                progress = True
            if diff == 0:
                break
        if not progress:
            raise RuntimeError(f"No adjustable marks left for {student_id}")


def feasible_bounds(
    marks: dict[tuple[str, str], int],
    student_id: str,
    frozen: set[tuple[str, str]],
) -> tuple[int, int]:
    """Return the lowest and highest totals still reachable for a student."""
    minimum = 0
    maximum = 0
    for subject_id in SUBJECT_IDS:
        key = (student_id, subject_id)
        if key in frozen:
            minimum += marks[key]
            maximum += marks[key]
        else:
            maximum += 100
    return minimum, maximum


def enforce_rank_edges(
    marks: dict[tuple[str, str], int],
    students: list[dict[str, str]],
    frozen: set[tuple[str, str]],
) -> None:
    """Keep exactly three tied totals and a two-way topper tie in 10-A.

    Every other student in a class is moved onto a unique total. Section A
    classmates stay strictly below the tied topper total.
    """
    by_class: dict[str, list[str]] = defaultdict(list)
    for student in students:
        by_class[student["class"]].append(student["student_id"])

    tie_pairs = (("STU001", "STU002"), ("STU011", "STU012"), ("STU051", "STU052"))
    protected_students = set(PROTECTED_MARKS)
    for left, right in tie_pairs:
        if student_total(marks, left) != student_total(marks, right):
            raise RuntimeError(f"Tie pair {left}/{right} is not equal")

    for class_name, member_ids in by_class.items():
        used: dict[int, set[str]] = defaultdict(set)
        for student_id in member_ids:
            if student_id in protected_students:
                used[student_total(marks, student_id)].add(student_id)
        for total, owners in used.items():
            if len(owners) > 1 and owners not in (
                {"STU001", "STU002"},
                {"STU011", "STU012"},
                {"STU051", "STU052"},
            ):
                raise RuntimeError(f"Unexpected protected collision at {total}: {owners}")

        for student_id in member_ids:
            if student_id in protected_students:
                continue
            low, high = feasible_bounds(marks, student_id, frozen)
            if class_name == "10" and section_of(student_id) == "A":
                high = min(high, 560)
            current = student_total(marks, student_id)
            if low <= current <= high and current not in used:
                used[current].add(student_id)
                continue
            target = None
            for delta in range(0, 601):
                for candidate in (current + delta, current - delta):
                    if low <= candidate <= high and candidate not in used:
                        target = candidate
                        break
                if target is not None:
                    break
            if target is None:
                raise RuntimeError(f"No free total for {student_id}")
            set_total(marks, student_id, target, frozen)
            used[target].add(student_id)


def build_attendance(
    rng: np.random.Generator,
    students: list[dict[str, str]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build clean attendance and a raw copy with a few over-attended rows.

    Missing months are omitted from both files. Rows where attended exceeds
    held exist only in the raw file, on months where the student was actually
    present for every class, so capping restores the clean value.
    """
    held_by_group: dict[tuple[str, str, str], int] = {}
    for class_name in CLASSES:
        for section in SECTIONS:
            for month in MONTHS:
                held_by_group[(class_name, section, month)] = int(rng.integers(20, 27))

    handcheck_ids = {
        "STU001", "STU002", "STU003", "STU004", "STU011", "STU012", "STU015",
        "STU020", "STU025", "STU030", "STU040", "STU041", "STU053", "STU060",
        "STU080", "STU100", "STU110", "STU125", "STU135", "STU149",
    }
    missing: set[tuple[str, str]] = set()
    eligible = [student["student_id"] for student in students if student["student_id"] not in handcheck_ids]
    rng.shuffle(eligible)
    for student_id in eligible[:18]:
        drop_count = int(rng.integers(1, 3))
        chosen = rng.choice(MONTHS, size=drop_count, replace=False)
        for month in chosen:
            missing.add((student_id, str(month)))

    clean_rows: list[dict[str, object]] = []
    for student in students:
        student_id = student["student_id"]
        months = [month for month in MONTHS if (student_id, month) not in missing]
        held_values = [
            held_by_group[(student["class"], student["section"], month)]
            for month in months
        ]
        total_held = sum(held_values)
        if student_id in LOW_ATTENDANCE_TARGETS:
            rate = LOW_ATTENDANCE_TARGETS[student_id] / 100
        else:
            band = int(rng.integers(0, 10))
            if band < 3:
                rate = float(rng.uniform(0.75, 0.85))
            elif band < 7:
                rate = float(rng.uniform(0.85, 0.95))
            else:
                rate = float(rng.uniform(0.95, 0.99))
        attended = [min(held, int(np.floor(held * rate))) for held in held_values]
        # Put leftover days on the earliest months without crossing held.
        target_attended = int(np.floor(total_held * rate))
        cursor = 0
        while sum(attended) < target_attended and cursor < len(attended) * 2:
            slot = cursor % len(attended)
            if attended[slot] < held_values[slot]:
                attended[slot] += 1
            cursor += 1
        want_low = student_id in LOW_ATTENDANCE_TARGETS
        guard = 0
        while guard < 500:
            guard += 1
            rounded = percentage_points(sum(attended), total_held)
            if want_low and rounded < 75:
                break
            if not want_low and rounded >= 75:
                break
            if want_low:
                for slot in range(len(attended)):
                    if attended[slot] > 0:
                        attended[slot] -= 1
                        break
            else:
                for slot in range(len(attended)):
                    if attended[slot] < held_values[slot]:
                        attended[slot] += 1
                        break
        else:
            raise RuntimeError(f"Could not tune attendance for {student_id}")
        for month, held, present in zip(months, held_values, attended):
            clean_rows.append(
                {
                    "student_id": student_id,
                    "month": month,
                    "classes_held": held,
                    "classes_attended": present,
                }
            )

    raw_rows = [dict(row) for row in clean_rows]
    full_rows = [row for row in raw_rows if row["classes_attended"] == row["classes_held"]]
    if len(full_rows) < 6:
        raise RuntimeError("Not enough full-attendance rows to plant attended > held cases")
    rng.shuffle(full_rows)
    for row in full_rows[:6]:
        row["classes_attended"] = int(row["classes_attended"]) + int(rng.integers(1, 5))
    return clean_rows, raw_rows


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    """Write a CSV, preserving blank strings."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def validate(
    students: list[dict[str, str]],
    marks: dict[tuple[str, str], int],
    raw_override: dict[tuple[str, str], str],
    attendance_clean: list[dict[str, object]],
    attendance_raw: list[dict[str, object]],
) -> None:
    """Fail fast if a required edge case was not actually created."""
    if len(students) != 150:
        raise RuntimeError("Expected 150 students")
    if len({student["section"] for student in students}) != 5:
        raise RuntimeError("Expected 5 sections")
    totals: dict[str, dict[str, int]] = defaultdict(dict)
    for student in students:
        totals[student["class"]][student["student_id"]] = student_total(marks, student["student_id"])
    pair_totals = [
        (totals["10"]["STU001"], totals["10"]["STU002"]),
        (totals["10"]["STU011"], totals["10"]["STU012"]),
        (totals["11"]["STU051"], totals["11"]["STU052"]),
    ]
    if any(left != right for left, right in pair_totals):
        raise RuntimeError(f"Tie pairs broke: {pair_totals}")
    tie_groups = 0
    for class_totals in totals.values():
        flipped: dict[int, int] = defaultdict(int)
        for total in class_totals.values():
            flipped[total] += 1
        tie_groups += sum(1 for count in flipped.values() if count > 1)
    if tie_groups < 3:
        raise RuntimeError(f"Expected at least 3 tie groups, found {tie_groups}")
    section_a = {
        student["student_id"]: totals["10"][student["student_id"]]
        for student in students
        if student["class"] == "10" and student["section"] == "A"
    }
    top_value = max(section_a.values())
    toppers = [student_id for student_id, total in section_a.items() if total == top_value]
    if sorted(toppers) != ["STU001", "STU002"]:
        raise RuntimeError(f"Section A topper tie missing: {toppers}")
    absent_like = sum(1 for value in raw_override.values() if value.strip().upper() in {"", "AB"})
    if absent_like < 20:
        raise RuntimeError("Not enough absent marks")
    over = sum(
        1
        for row in attendance_raw
        if int(row["classes_attended"]) > int(row["classes_held"])
    )
    if over < 6:
        raise RuntimeError("Not enough attended > held rows")
    recorded = {(row["student_id"], row["month"]) for row in attendance_clean}
    expected = {(student["student_id"], month) for student in students for month in MONTHS}
    if len(expected - recorded) < 10:
        raise RuntimeError("Not enough missing attendance months")
    low = 0
    by_student: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in attendance_clean:
        by_student[str(row["student_id"])].append(row)
    for rows in by_student.values():
        pct = percentage_points(
            sum(int(row["classes_attended"]) for row in rows),
            sum(int(row["classes_held"]) for row in rows),
        )
        if pct < 75:
            low += 1
    if low < 10:
        raise RuntimeError(f"Expected a low-attendance cohort, found {low}")
    print(f"students={len(students)} clean_mark_cells={len(marks)} absent_or_blank={absent_like}")
    print(f"tie_groups={tie_groups} low_attendance_students={low} missing_months={len(expected - recorded)} over_attended_raw={over}")
    print(f"section_A_topper_total={top_value} tie_totals={pair_totals}")


def main() -> None:
    """Write students.csv, subjects.csv, marks.csv, and attendance.csv."""
    _, raw_dir = project_paths()
    rng = np.random.default_rng(SEED)
    students = build_students(rng)
    marks = base_marks(rng, students)
    raw_override, frozen = apply_frozen_edge_marks(marks, rng)
    for student_id in PROTECTED_MARKS:
        for subject_id in SUBJECT_IDS:
            frozen.add((student_id, subject_id))
    enforce_rank_edges(marks, students, frozen)
    attendance_clean, attendance_raw = build_attendance(rng, students)
    validate(students, marks, raw_override, attendance_clean, attendance_raw)

    name_noise = np.random.default_rng(SEED + 1)
    raw_students: list[dict[str, object]] = []
    for index, student in enumerate(students):
        row = dict(student)
        if index % 5 == 0:
            row["name"] = dirty_name(student["name"], name_noise)
        if index % 7 == 0:
            row["gender"] = dirty_gender(student["gender"], name_noise)
        raw_students.append(row)

    mark_rows: list[dict[str, object]] = []
    duplicate_rows: list[dict[str, object]] = []
    duplicate_keys = [
        key
        for key in sorted(marks)
        if key[0] not in PROTECTED_MARKS and key not in raw_override
    ][:6]
    for student in students:
        for subject_id in SUBJECT_IDS:
            key = (student["student_id"], subject_id)
            if key in raw_override:
                shown: object = raw_override[key]
            else:
                shown = marks[key]
            mark_rows.append(
                {
                    "student_id": student["student_id"],
                    "subject_id": subject_id,
                    "marks_obtained": shown,
                }
            )
    for key in duplicate_keys:
        duplicate_rows.append(
            {
                "student_id": key[0],
                "subject_id": key[1],
                "marks_obtained": int(marks[key]) - 3,
            }
        )

    write_csv(raw_dir / "students.csv", ["student_id", "name", "class", "section", "gender"], raw_students)
    write_csv(raw_dir / "subjects.csv", ["subject_id", "subject_name", "max_marks"], [
        {"subject_id": sid, "subject_name": name, "max_marks": max_marks}
        for sid, name, max_marks in SUBJECTS
    ])
    write_csv(
        raw_dir / "marks.csv",
        ["student_id", "subject_id", "marks_obtained"],
        mark_rows + duplicate_rows,
    )
    write_csv(
        raw_dir / "attendance.csv",
        ["student_id", "month", "classes_held", "classes_attended"],
        attendance_raw,
    )
    print(f"Wrote raw files to {raw_dir}")
    print(f"marks_rows={len(mark_rows) + len(duplicate_rows)} duplicates={len(duplicate_rows)}")
    print(f"attendance_rows={len(attendance_raw)}")


if __name__ == "__main__":
    main()
