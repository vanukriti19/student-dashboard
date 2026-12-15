# Hand-check result

Twenty students were recalculated from `data/raw` with a separate script (`src/handcheck.py`).
That script uses the csv module and loops. It does not call the pipeline functions.

## Coverage inside the 20

- Absent in at least one subject: 4
- Low attendance: 4
- Students who share a total with another sample student in the same class: 4
- Overall fail: 7
- Borderline mark or percentage (40, 50, or 90): 6

## Pipeline comparison

Pipeline match: 20/20.

All 20 students match `data/clean/student_summary.csv` on total, percentage, grade, dense rank, pass/fail, attendance percentage, and the low-attendance flag.

## SQLite mirror of the Oracle procedure

SQLite match: 20/20 against the same manual figures.

Oracle itself was not executed in this environment. The SQLite script repeats the procedure's cursor-style totals, half-up percentages, grade bands, pass rule, and dense rank.

