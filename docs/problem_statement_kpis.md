# Problem statement and KPIs

## Problem

Class teachers can see a mark sheet and an attendance register, but not one result that answers who passed, who topped the class when two students tie, and who is below the attendance cutoff. Absences are written as `AB` or left blank, a few marks fall outside 0 to 100, and a few attendance rows claim more classes attended than classes held. Those files cannot go straight into a dashboard.

This project builds a repeatable path from those extracts to a class-results model. Python cleans and merges the files. An Oracle procedure applies the grade and rank rules. Power BI (or the CSV kit in `powerbi/`) presents pass rate, toppers, and low attendance.

## Objectives

- Produce one row per student with total, percentage, grade, pass/fail, dense rank, and attendance percentage.
- Keep an audit of every cleaning change.
- Prove the grade rules on 20 hand-checked students, including absences, low attendance, ties, a failure, and a boundary mark.
- Give a teacher a three-page dashboard: overview, toppers, and attendance risk.

## Scope

In scope: 150 synthetic students, classes 10–12, sections A–E, six subjects, eight months of attendance (April–November 2025), and the reports listed in the README.

Out of scope: a live school database, a generated `.pbix` file, and an Oracle installation in this workspace. The Oracle scripts are ready to run. Their logic was mirror-tested in SQLite.

## Business rules

| Rule | Definition |
| --- | --- |
| Absent mark | `AB` or blank becomes 0, `is_absent = 1`, and the subject is not a pass. |
| Pass mark | 40 on each subject. |
| Overall pass | The student passed every subject. One absence or one mark under 40 is an overall fail. |
| Percentage | Total marks / total maximum × 100, half-up to 2 decimal places. |
| Grade | ≥90 A+, ≥80 A, ≥70 B+, ≥60 B, ≥50 C, ≥40 D, otherwise F. Grade uses the rounded percentage. |
| Attendance % | Total classes attended / total classes held × 100, half-up to 2 decimals. Missing months are not imputed. |
| Low attendance | Attendance percentage below 75.00. The cutoff is a config value (`LOW_ATTENDANCE_THRESHOLD`). Exactly 75.00 is not low. |
| Rank | `DENSE_RANK` of total marks within class, highest first. Ties share the rank. The next distinct total takes the next integer. |
| Invalid marks | Below 0 or above the subject maximum are clipped to that range and flagged. |
| Invalid attendance | `classes_attended` above `classes_held` is capped at classes held and flagged. |
| Duplicates | The first mark row for a student and subject is kept. Later duplicates are dropped. |

Grade does not by itself decide pass/fail. A student can be grade D or C and still fail because one subject was missed.

## KPI formulas

- **Pass rate %** = students who passed every subject / students × 100.
- **Average percentage** = mean of student percentages.
- **Average attendance %** = mean of student attendance percentages.
- **Topper** = every student whose total equals the maximum in that class, or in that class and section. Ties stay on the list.
- **Low-attendance count** = students with attendance percentage < 75.
- **Grade distribution** = count of students in each grade.
- **Subject average** = mean of `marks_obtained` after cleaning, so absences contribute 0.
- **Subject failure** = absent or marks below 40.
- **Attendance vs marks** = Pearson correlation of attendance percentage and marks percentage, plus average marks percentage by attendance band (Below 75, 75 to 84, 85 to 94, 95 and above).

## Assumptions

- The cohort is one academic extract: three classes, five sections, ten students in each class-section.
- Every subject has a maximum of 100. The pass mark is the same for every subject.
- Recorded attendance months are the months that count. A missing month is a gap in the extract, not a month of zero attendance.
- Rank is within class, not across the whole school and not within section. Section toppers are a separate list based on the section maximum.
- Names in the raw file may have extra spaces or odd casing. The clean name is title case.
- The synthetic generator uses seed 42 so a fresh run reproduces the same files.

## Personas

A class teacher uses the low-attendance list and the subject failure counts. A coordinator uses pass rate by section and the topper list, including ties. A reviewer uses the hand-check report to confirm the grade rules before the dashboard is published.
