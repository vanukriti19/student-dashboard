# Power BI build guide

A `.pbix` file cannot be generated from this repository. These steps build the three-page class-results report in Power BI Desktop. The clean files are already in `powerbi/data`. The layout mockup is `dashboard_mockup.png` and `dashboard_mockup.html`. Import `theme.json` before placing visuals.

## 1. Connect

**CSV path (works without Oracle)**

1. Get data → Text/CSV.
2. Load each file in `powerbi/data`: `dim_student`, `dim_subject`, `fact_marks`, `fact_attendance`, `student_summary`.
3. Choose **Transform data** so the Power Query steps below are visible in the Applied Steps pane.

**Oracle path**

1. Get data → Oracle database.
2. Use Import mode.
3. Load `DIM_STUDENT`, `DIM_SUBJECT`, `FACT_MARKS`, `FACT_ATTENDANCE`, and `STUDENT_RESULT` after `sp_compute_results` has been run.
4. Also load `VW_CLASS_PASS_RATE`, `VW_TOPPERS`, `VW_LOW_ATTENDANCE`, `VW_SUBJECT_AVG`, `VW_GRADE_DISTRIBUTION`, and `VW_ATTENDANCE_VS_MARKS` if you want the SQL shapes as a check against the DAX.

The field list below uses the CSV names. If you connected to Oracle, substitute `student_name`, `class_name`, `section_name`, and `month_key`.

## 2. Power Query steps

Apply these steps on each CSV:

1. Source from the file path.
2. Promoted headers (Power BI does this on CSV by default; confirm the first row is not data).
3. Set types:
   - ids and names: text
   - `class`, `section`, `gender`, `grade`, `pass_fail`, `month`: text
   - `marks_obtained`, `is_absent`, `is_mark_corrected`, `max_marks`, `pass_marks`: whole number
   - `classes_held`, `classes_attended`, `was_capped`, `total_marks`, `rank_in_class`, `low_attendance_flag`: whole number
   - `percentage`, `attendance_pct`: decimal number
4. Do not fill missing attendance months. A missing month is not a zero.
5. Close and apply.

Optional check query: row counts should be 150 students, 6 subjects, 900 marks, 1,171 attendance rows, 150 summary rows.

## 3. Relationships

Model view, cardinality many-to-one, single filter direction:

| From | To | Key |
| --- | --- | --- |
| fact_marks | dim_student | student_id |
| fact_marks | dim_subject | subject_id |
| fact_attendance | dim_student | student_id |
| student_summary | dim_student | student_id |

`student_summary` to `dim_student` is one-to-one. Hide `dim_student[name]`, `class`, and `section` if both tables expose them, and use the copies on `student_summary` for the result visuals. Keep `dim_student` for the relationship. Subject visuals use `dim_subject[subject_name]` and `fact_marks`.

There is no relationship from `fact_attendance` to `student_summary`. Both filter through `dim_student`. For the scatter chart, use `attendance_pct` and `percentage` on `student_summary` directly so you do not double-count months.

## 4. Theme, columns, measures

1. View → Themes → Browse for themes → `powerbi/theme.json`.
2. Create the calculated columns and measures in `dax_measures.md`.
3. Sort `grade` by `Grade Sort` and `Attendance Band` by a 1–4 sort column.

## 5. Slicers (sync them on all pages)

Put a slicer panel on the left of each page, or use View → Sync slicers.

| Slicer | Field |
| --- | --- |
| Class | student_summary[class] |
| Section | student_summary[section] |
| Subject | dim_subject[subject_name] |
| Grade | student_summary[grade] |
| Attendance band | student_summary[Attendance Band] |

The subject slicer filters `fact_marks` through `dim_subject`. It will not reduce student KPI cards unless those cards are built from `fact_marks`. That is intended: the pass-rate cards describe students, and the subject chart describes marks. If a class demo needs the subject slicer to filter the cards too, build a second pass-rate measure on `fact_marks` and say so on the page. The default cards stay on `student_summary`.

## 6. Drill-down

- On the class pass-rate bar chart: axis hierarchy **class → section → student name**. Turn on drill down. Clicking a class shows its sections, then its students.
- On the subject average bar chart: axis hierarchy **subject name → student name** from `fact_marks` (student name via the relationship). Drill from a subject into the students who sat it.

## 7. Page 1 — Overview

| Visual | Field wells |
| --- | --- |
| Card: Total Students | `Total Students` |
| Card: Pass Count | `Pass Count` |
| Card: Pass Rate % | `Pass Rate %` |
| Card: Avg Percentage | `Avg Percentage` |
| Card: Avg Attendance % | `Avg Attendance %` |
| Card: Low Attendance Count | `Low Attendance Count` |
| Gauge: pass rate | Value: `Pass Rate %`. Minimum 0, maximum 1, target 0.75. |
| Column chart: grade distribution | Axis: `grade`. Values: `Students in Grade`. |
| Bar chart: pass rate by section | Axis: `class`, then `section`. Values: `Pass Rate %`. Drill on. |
| Bar chart: subject average | Axis: `dim_subject[subject_name]`. Values: `Subject Average`. Drill to student name. |
| Clustered column: attendance band vs marks | Axis: `Attendance Band`. Values: `Avg Percentage`. |

## 8. Page 2 — Toppers and Ranking

| Visual | Field wells |
| --- | --- |
| Card: Topper Marks | `Topper Marks` (responds to the class slicer) |
| Table: class rank 1 | Filter `rank_in_class = 1`. Columns: class, section, student_id, name, total_marks, percentage, grade, `Rank With Ties`. |
| Table: section toppers | Filter `Is Section Topper = 1`. Same columns. Two rows appear when a section ties. |
| Table: full rank | Columns: class, rank_in_class, student_id, name, total_marks, percentage, grade, tie_flag. Sort by class, then rank, then student_id. |
| Matrix | Rows: class, section, name. Values: total_marks, percentage. This is the Class > Section > Student drill. |

Conditional formatting on `tie_flag`: when the value is 1, background `#F4E4C4` so ties are visible without dropping a student.

## 9. Page 3 — Attendance Risk

| Visual | Field wells |
| --- | --- |
| Card: Low Attendance Count | `Low Attendance Count` |
| Card: Low Attendance Avg Percentage | `Low Attendance Avg Percentage` |
| Card: Attendance Marks Correlation | `Attendance Marks Correlation` |
| Table: low attendance | Filter `low_attendance_flag = 1`. Columns: student_id, name, class, section, attendance_pct, classes_held, classes_attended, percentage, pass_fail. |
| Scatter | X-axis: `attendance_pct`. Y-axis: `percentage`. Details: `student_id`. Legend: `pass_fail`. A constant line at x = 75 marks the cutoff. |
| Line or column: month attendance | Axis: `fact_attendance[month]`. Values: sum of classes_attended / sum of classes_held, or a measure `DIVIDE ( SUM ( fact_attendance[classes_attended] ), SUM ( fact_attendance[classes_held] ) )`. |

Conditional formatting on the low-attendance table:

- `attendance_pct` below 65: background `#F4C7C3`
- `attendance_pct` from 65 up to but not including 75: background `#F8E3C4`
- `pass_fail = Fail`: font `#9C2F2F`

## 10. Check the file against the pipeline

With no slicers applied, the cards should match `docs/insights_summary.md`:

- Total students 150
- Pass rate, average percentage, low-attendance count, and the class 10 / class 11 ties as printed in that file

If a tie shows only one student, the visual is using `TOPN` or a filter that keeps a single row. Use `rank_in_class = 1` or `Is Section Topper = 1` instead.
