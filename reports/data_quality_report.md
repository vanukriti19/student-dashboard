# Data quality report

Produced by `src/clean_and_merge.py` from the seed-42 raw extracts.
Counts below are computed from the frames in memory during that run.

## Row counts

| Table | Raw rows | Clean rows |
| --- | --- | --- |
| students / dim_student | 150 | 150 |
| subjects / dim_subject | 6 | 6 |
| marks / fact_marks | 906 | 900 |
| attendance / fact_attendance | 1171 | 1171 |
| student_summary | n/a | 150 |

## Cleaning actions

| Action | Count |
| --- | --- |
| Names normalised (trim / title case) | 30 |
| Gender codes normalised | 16 |
| Duplicate student rows removed | 0 |
| Duplicate mark rows removed | 6 |
| Absent marks (AB or blank) stored as 0 | 27 |
| Out-of-range marks clipped to 0..max | 8 |
| Duplicate attendance rows removed | 0 |
| Attendance rows capped at classes held | 6 |
| Negative classes_attended raised to 0 | 0 |
| Attendance rows dropped for classes_held <= 0 | 0 |
| Missing student-month slots (not imputed) | 29 |
| Expected student-month slots | 1200 |

## Result checks

| Check | Value |
| --- | --- |
| Students | 150 |
| Overall pass | 103 |
| Overall fail | 47 |
| Pass rate % | 68.67 |
| Low attendance (below 75%) | 18 |
| Tie groups (same class and total) | 3 |
| Students sharing a tied total | 6 |

## Grade distribution

| Grade | Students |
| --- | --- |
| A | 3 |
| A+ | 3 |
| B | 61 |
| B+ | 42 |
| C | 30 |
| D | 10 |
| F | 1 |

## Ties

| Class | Total marks | Rank | Student |
| --- | --- | --- | --- |
| 10 | 561 | 1 | STU001 |
| 10 | 561 | 1 | STU002 |
| 10 | 420 | 17 | STU011 |
| 10 | 420 | 17 | STU012 |
| 11 | 480 | 1 | STU051 |
| 11 | 480 | 1 | STU052 |

## Nulls in clean tables

### dim_student

No nulls or blank values.

### dim_subject

No nulls or blank values.

### fact_marks

| Column | Null or blank |
| --- | --- |
| raw_marks_value | 13 |

### fact_attendance

No nulls or blank values.

### student_summary

No nulls or blank values.

## Rules applied

- Absent (`AB` or blank) becomes 0 marks, `is_absent=1`, and that subject is not a pass.
- Marks below 0 or above the subject maximum are clipped and flagged `is_mark_corrected=1`.
- Duplicate mark keys keep the first row.
- `classes_attended` greater than `classes_held` is capped and flagged `was_capped=1`.
- Missing months are left missing. Attendance uses recorded months only.
- Percentage and attendance percentage use half-up rounding to 2 decimal places.
- Rank is dense within class on total marks. Ties share the rank.
- Low attendance is attendance percentage below 75.00.
