# SQLite mirror of the Oracle result logic

Oracle Database was not available in this workspace, so the calculation in `oracle/03_procedures.sql` was mirrored with SQLite aggregates and `DENSE_RANK`.

- Students compared: 150
- Mismatches against `student_summary.csv`: 0

All students match the Python pipeline on total, percentage, grade, pass/fail, dense rank, attendance percentage, and the low-attendance flag.

What was not executed: `sqlplus`, PL/SQL compilation, `DBMS_OUTPUT`, and the Oracle views. Those scripts are written for Oracle 19c / XE and follow this same calculation.
