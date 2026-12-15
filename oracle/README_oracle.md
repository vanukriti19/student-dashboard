# Oracle run guide

These scripts target Oracle Database 19c and Oracle XE. They were written and mirror-tested here. This workspace does not have Oracle installed, so `sqlplus` was not executed. `src/sqlite_mirror.py` runs the same totals, half-up percentages, grade bands, pass rule, and `DENSE_RANK` in SQLite and compares every student with the Python summary.

## Order

From the `oracle` directory:

```text
sqlplus user/password@localhost/XEPDB1 @run_all.sql
```

`run_all.sql` does the following:

1. `01_ddl.sql` drops and creates the tables, keys, checks, and indexes.
2. `02_load.sql` inserts the clean dimensions and facts.
3. `03_procedures.sql` compiles `fn_get_grade` and `sp_compute_results`.
4. `sp_compute_results` fills `STUDENT_RESULT` and commits.
5. `04_views.sql` creates the dashboard views.
6. `02b_expected.sql` loads the Python summary into `EXPECTED_RESULT`.
7. `06_validation.sql` compares procedure output with that summary and with the 20 hand-check students. A mismatch raises an application error.

Run the analytical listing separately:

```text
sqlplus user/password@localhost/XEPDB1 @05_queries.sql
```

Regenerate the load scripts after a pipeline run:

```text
python src/make_insert_scripts.py
```

## SQL*Loader alternative

Control files live in `oracle/ctl`. Run them from the project root after `01_ddl.sql`, parents before children:

```text
sqlldr user/password@localhost/XEPDB1 control=oracle/ctl/dim_subject.ctl
sqlldr user/password@localhost/XEPDB1 control=oracle/ctl/dim_student.ctl
sqlldr user/password@localhost/XEPDB1 control=oracle/ctl/fact_marks.ctl
sqlldr user/password@localhost/XEPDB1 control=oracle/ctl/fact_attendance.ctl
```

The control files expect `data/clean` next to `oracle`. Paths inside the files are relative to the working directory (`../data/clean/...` when the working directory is `oracle`). If you launch `sqlldr` from the project root, edit the `INFILE` paths to `data/clean/...` or run from `oracle`.

## What the procedure logs

`SET SERVEROUTPUT ON` is included. For each student the procedure prints:

- `ABSENT student=... subjects=...` when one or more subjects were absent
- `LOW_ATTENDANCE student=... pct=...` when attendance is below 75

On failure it rolls back and re-raises the error.

## Export views to CSV

SQL*Plus:

```text
SET MARKUP CSV ON
SET FEEDBACK OFF
SPOOL vw_class_pass_rate.csv
SELECT * FROM vw_class_pass_rate;
SPOOL OFF
SPOOL vw_toppers.csv
SELECT * FROM vw_toppers;
SPOOL OFF
SPOOL vw_low_attendance.csv
SELECT * FROM vw_low_attendance ORDER BY attendance_pct, student_id;
SPOOL OFF
```

SQL Developer: open the view, right-click the grid, and choose Export.

Power BI can connect to these views directly, or to the CSVs in `powerbi/data` when Oracle is not the class source.
