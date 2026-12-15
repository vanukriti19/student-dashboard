# Entity relationship and data dictionary

The model is a star. `FACT_MARKS` and `FACT_ATTENDANCE` sit at the centre. `STUDENT_RESULT` is the one-row-per-student snapshot produced by `sp_compute_results`. `docs/er_diagram.png` is the same layout as a picture.

```mermaid
erDiagram
    DIM_STUDENT ||--o{ FACT_MARKS : has
    DIM_SUBJECT ||--o{ FACT_MARKS : has
    DIM_STUDENT ||--o{ FACT_ATTENDANCE : has
    DIM_STUDENT ||--|| STUDENT_RESULT : summarises

    DIM_STUDENT {
        varchar student_id PK
        varchar student_name
        varchar class_name
        varchar section_name
        char gender
    }
    DIM_SUBJECT {
        varchar subject_id PK
        varchar subject_name
        number max_marks
        number pass_marks
    }
    FACT_MARKS {
        varchar student_id PK
        varchar subject_id PK
        number marks_obtained
        number is_absent
        number is_mark_corrected
        varchar raw_marks_value
    }
    FACT_ATTENDANCE {
        varchar student_id PK
        varchar month_key PK
        number classes_held
        number classes_attended
        number was_capped
    }
    STUDENT_RESULT {
        varchar student_id PK
        number total_marks
        number percentage
        varchar grade
        varchar pass_fail
        number rank_in_class
        number attendance_pct
        number low_attendance_flag
    }
```

CSV names in `data/clean` use `name`, `class`, `section`, and `month`. The Oracle load renames them to `student_name`, `class_name`, `section_name`, and `month_key` so the tables avoid awkward identifiers. Power BI can use the CSV names as-is.

## Data dictionary

### dim_student

| Column | Description |
| --- | --- |
| student_id | Stable id, `STU001` to `STU150`. |
| name / student_name | Title-case name after trimming. |
| class / class_name | `10`, `11`, or `12`. |
| section / section_name | `A` through `E`. |
| gender | `M` or `F`. |

### dim_subject

| Column | Description |
| --- | --- |
| subject_id | `SUB01` to `SUB06`. |
| subject_name | Mathematics, Science, English, Social Studies, Hindi, Computer Science. |
| max_marks | 100 for every subject in this extract. |
| pass_marks | 40. |

### fact_marks

| Column | Description |
| --- | --- |
| student_id, subject_id | One row per student and subject after duplicate removal. |
| marks_obtained | Integer 0 to 100. Absences are stored as 0. |
| is_absent | 1 when the raw value was `AB` or blank. |
| is_mark_corrected | 1 when a value below 0 or above the maximum was clipped. |
| raw_marks_value | The original cell, kept for the quality report. |

### fact_attendance

| Column | Description |
| --- | --- |
| student_id, month / month_key | Month key `YYYY-MM`. Missing months have no row. |
| classes_held | Classes scheduled. Must be positive. |
| classes_attended | Classes attended, never above classes held after cleaning. |
| was_capped | 1 when the raw attended value was reduced to classes held. |

### student_summary / STUDENT_RESULT

| Column | Description |
| --- | --- |
| total_marks | Sum of the six subject marks. |
| max_total | Sum of the subject maxima. 600 in this extract. |
| percentage | Half-up percentage to two decimals. |
| grade | Band from the rounded percentage. |
| subjects_passed / subjects_failed | Counts after the pass and absence rules. |
| absent_subjects | Subjects with `is_absent = 1`. |
| pass_fail | `Pass` only when every subject is passed. |
| rank_in_class | Dense rank of total marks within class. |
| tie_flag | 1 when another student in the class has the same total. Present on the CSV summary. |
| classes_held, classes_attended | Summed across recorded months. |
| months_recorded | How many month rows the student has. |
| attendance_pct | Half-up attendance percentage. |
| low_attendance_flag | 1 when attendance percentage is below 75. |

`EXPECTED_RESULT` is a validation table with the same measures as `STUDENT_RESULT`, loaded from the Python summary so `06_validation.sql` can use `MINUS`.
