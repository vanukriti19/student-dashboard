# Student Performance and Attendance Dashboard

Merges student marks and attendance data, computes grades and class ranks, and prepares an Oracle (PL/SQL) layer and a Power BI dashboard showing pass rate, toppers and low-attendance students.

Domain: HR and education. All data is synthetic (seed 42) and deliberately contains dirty records so the cleaning and edge-case handling can be shown.

## Architecture

```
generate_data.py -> data/raw/*.csv
        |
clean_and_merge.py -> data/clean/*.csv  (+ copy in powerbi/data/)
        |                     |
        |                     +--> Oracle: 01_ddl -> 02_load -> 03_procedures (sp_compute_results) -> 04_views
        |                     |
        |                     +--> Power BI: star schema, DAX measures, 3 report pages
        |
handcheck.py (independent calculation, 20 students)
sqlite_mirror.py (mirrors the PL/SQL logic for testing)
build_reports.py -> insights, demo script, mockup, ER image
```

## Business rules

- Absent (AB or blank) is stored as 0, flagged `is_absent = 1`, and counts as a fail in that subject.
- Pass mark is 40 per subject. Overall pass means passing every subject.
- Grade by percentage: A+ >= 90, A >= 80, B+ >= 70, B >= 60, C >= 50, D >= 40, else F.
- Attendance % = attended / held x 100. Low attendance is below 75%.
- Rank is DENSE_RANK on total marks within a class, so ties share a rank.

Full definitions: `docs/problem_statement_kpis.md`.

## Folder structure

```
data/raw, data/clean      raw and cleaned CSVs
src/                      Python pipeline
notebooks/cleaning.ipynb  notebook version of the cleaning
oracle/                   DDL, load, PL/SQL, views, queries, validation, SQL*Loader controls
powerbi/                  build guide, DAX measures, theme, dashboard mockup, data
handcheck/                20-student manual calculation
outputs/                  low_attendance_list.csv, toppers.csv
reports/                  data quality, hand-check and SQLite mirror reports
docs/                     problem statement, ER diagram, insights, demo script
```

## How to run

Requires Python 3.10+.

```
pip install -r requirements.txt
python src/run_all.py
```

This regenerates the raw data, cleans and merges it, builds the Oracle insert scripts, runs the SQLite mirror test and the hand-check, and rewrites the reports and docs.

Oracle (19c or XE), from the `oracle` folder:

```
sqlplus user/password@localhost/XEPDB1 @run_all.sql
```

See `oracle/README_oracle.md` for details. Power BI steps are in `powerbi/POWERBI_BUILD_GUIDE.md` and the measures in `powerbi/dax_measures.md`.

## Results

- 150 students, 68.67% overall pass rate (103 pass, 47 fail).
- 18 students below 75% attendance (`outputs/low_attendance_list.csv`).
- Three tie groups in rank, including a tied topper in classes 10 and 11 (`outputs/toppers.csv`).
- Hand-check: 20 of 20 students match on total, percentage, grade, rank, pass/fail and attendance (`reports/handcheck_result.md`).
- SQLite mirror of the PL/SQL logic: 150 of 150 students match (`reports/sqlite_mirror_result.md`).

Data cleaning counts are in `reports/data_quality_report.md` and the findings in `docs/insights_summary.md`.

## Screenshots

Add after building the dashboard in Power BI Desktop:

- `docs/screenshots/overview.png`
- `docs/screenshots/toppers.png`
- `docs/screenshots/attendance_risk.png`

A layout reference is in `powerbi/dashboard_mockup.png`.

## Limitations

- Data is synthetic, so findings (for example the near-zero attendance and marks correlation) describe the generated data, not a real school.
- The Oracle scripts were mirror-tested in SQLite. They have not been executed against a live Oracle instance in the build environment, so run `run_all.sql` and keep the output for your demo.
- The `.pbix` file must be built in Power BI Desktop from the guide.

## Future work

- Term-wise trends and multi-year comparison.
- Automated email alerts for low attendance.
- Row-level security so teachers see only their own sections.
