# DAX measures and calculated columns

Create these on `student_summary` unless a measure says otherwise. Format percentages as `0.00%` only when the measure already returns a ratio. The columns `percentage` and `attendance_pct` are already 0–100 numbers, so card format should be `0.00`, not a second multiplication by 100.

The low-attendance threshold is 75, the same value as the Python config and the Oracle views.

## Calculated columns

```DAX
Attendance Band =
SWITCH (
    TRUE (),
    student_summary[attendance_pct] < 75, "Below 75",
    student_summary[attendance_pct] < 85, "75 to 84",
    student_summary[attendance_pct] < 95, "85 to 94",
    "95 and above"
)
```

```DAX
Class Section = student_summary[class] & "-" & student_summary[section]
```

```DAX
Is Pass = IF ( student_summary[pass_fail] = "Pass", 1, 0 )
```

On `fact_marks`, after the relationship to `dim_subject` exists:

```DAX
Subject Failed =
IF (
    fact_marks[is_absent] = 1
        || fact_marks[marks_obtained] < RELATED ( dim_subject[pass_marks] ),
    1,
    0
)
```

Sort `grade` with a small helper column so A+ does not sort after A:

```DAX
Grade Sort =
SWITCH (
    student_summary[grade],
    "A+", 1,
    "A", 2,
    "B+", 3,
    "B", 4,
    "C", 5,
    "D", 6,
    "F", 7
)
```

In the model view, set **Sort by column** on `grade` to `Grade Sort`. Do the same idea for `Attendance Band` if the bands sort alphabetically: Below 75 = 1, 75 to 84 = 2, 85 to 94 = 3, 95 and above = 4.

## Measures

```DAX
Total Students = DISTINCTCOUNT ( student_summary[student_id] )
```

```DAX
Pass Count = CALCULATE ( [Total Students], student_summary[pass_fail] = "Pass" )
```

```DAX
Fail Count = [Total Students] - [Pass Count]
```

```DAX
Pass Rate % = DIVIDE ( [Pass Count], [Total Students] )
```

```DAX
Avg Percentage = AVERAGE ( student_summary[percentage] )
```

```DAX
Avg Attendance % = AVERAGE ( student_summary[attendance_pct] )
```

```DAX
Low Attendance Count =
CALCULATE ( [Total Students], student_summary[low_attendance_flag] = 1 )
```

```DAX
Low Attendance Avg Percentage =
CALCULATE ( [Avg Percentage], student_summary[low_attendance_flag] = 1 )
```

```DAX
Topper Marks =
MAX ( student_summary[total_marks] )
```

`Topper Marks` respects filters. On a table with class and section, it is the maximum total in that group. Every student whose total equals that maximum is a tied topper. Do not use `TOPN` alone, because `TOPN` will drop the second student in a tie when it keeps one row.

`Is Section Topper` is a calculated column, not a measure. A measure would collapse the tie to one selected total.

```DAX
Is Section Topper =
VAR SectionMax =
    CALCULATE (
        MAX ( student_summary[total_marks] ),
        ALLEXCEPT ( student_summary, student_summary[class], student_summary[section] )
    )
RETURN
    IF ( student_summary[total_marks] = SectionMax, 1, 0 )
```

Filter the section topper table to `Is Section Topper = 1`. Every student on the shared maximum stays visible.

```DAX
Rank With Ties = SELECTEDVALUE ( student_summary[rank_in_class] )
```

The rank column is already a dense rank within class. This measure just exposes it. When a card has no single student in context it stays blank, which is what we want.

```DAX
Students in Grade = [Total Students]
```

Put `grade` on the axis of a column chart and `Students in Grade` on the values. The filter context does the grouping.

```DAX
Subject Average = AVERAGE ( fact_marks[marks_obtained] )
```

```DAX
Subject Fail Count = SUM ( fact_marks[Subject Failed] )
```

```DAX
Attendance Marks Correlation =
VAR AvgAttendance = [Avg Attendance %]
VAR AvgMarks = [Avg Percentage]
RETURN
    DIVIDE (
        SUMX (
            student_summary,
            ( student_summary[attendance_pct] - AvgAttendance )
                * ( student_summary[percentage] - AvgMarks )
        ),
        SQRT (
            SUMX ( student_summary, ( student_summary[attendance_pct] - AvgAttendance ) ^ 2 )
                * SUMX ( student_summary, ( student_summary[percentage] - AvgMarks ) ^ 2 )
        )
    )
```

That correlation measure is the Pearson coefficient under the current filter. It should sit close to the figure in `docs/insights_summary.md` when no slicer is applied.

## What not to do

- Do not recompute pass/fail from percentage. A student at 48.67 can still fail because one subject is absent.
- Do not break ties with `RANKX` unless the last argument and the ties method are `Dense`. The published column `rank_in_class` is already correct. Prefer it.
- Do not average the raw `marks_obtained` text. The model should use the clean integer column.
