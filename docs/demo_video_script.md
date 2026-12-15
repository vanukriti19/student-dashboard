# Demo video script

Target length: 3 to 4 minutes. Narration is written to be read aloud. On-screen actions are in brackets. Numbers match `docs/insights_summary.md`.

## Scene 1 — Problem (about 30 seconds)

[Open the title slide: Student Performance and Attendance Dashboard.]

"This project joins student marks and monthly attendance for 150 students in classes 10, 11, and 12. The question we had to answer is not just who scored the most. A student passes only when every subject is 40 or above, absences count as zero and as a fail, and anyone under 75 percent attendance is on a risk list. Rank uses dense rank, so a tie shares the place instead of being broken by student id."

## Scene 2 — Data quality (about 40 seconds)

[Show `reports/data_quality_report.md`, then a few raw mark cells with AB, a blank, 105, and -5.]

"The raw files were generated with seed 42 and then dirtied on purpose. Cleaning trims names, drops six duplicate mark rows, stores 27 absences as zero with an absent flag, clips eight out-of-range marks back into 0 to 100, and caps six attendance rows where classes attended was higher than classes held. Twenty-nine student-months are missing and were not invented. The quality report records each of those counts."

## Scene 3 — Overview page (about 50 seconds)

[Switch to the Power BI Overview page. Point at the KPI cards, the pass-rate gauge, and the grade column chart. Slice Class to 10, then clear it.]

"On the overview, 103 of 150 students pass, which is 68.67 percent. Average percentage is 65.30 and average attendance is 85.93 percent. The grade chart shows the middle bands carrying most of the cohort. Class 10 section E leads on pass rate at 90.00 percent. Class 11 section E is at 40.00 percent. The class slicer filters every visual on the page."

## Scene 4 — Toppers and ties (about 45 seconds)

[Open Toppers and Ranking. Show the class 10 rank 1 rows, then drill from class to section to student.]

"Class 10 rank 1 is a tie: two students on 561 marks, 93.50 percent, grade A+. Class 11 rank 1 is also a tie, on 480 marks and grade A. Dense rank means the next student is rank 2, not rank 3. There is a third tie in class 10 at 420 marks. The topper view keeps every student who shares the section maximum, so a section cup is not awarded to only one id when the totals match."

## Scene 5 — Attendance risk (about 45 seconds)

[Open Attendance Risk. Point at the low-attendance table and the scatter of attendance against percentage.]

"18 students are below 75 percent attendance. Their average percentage is 64.46, compared with 65.42 for the rest of the school. 7 of the 18 are also failing. The correlation between attendance and marks is -0.008. Separately, 46 students fail the year even though their overall percentage is still 40 or higher, usually because one subject is absent or under 40. Computer Science is the weakest subject, averaging 63.43."

## Scene 6 — Proof and close (about 30 seconds)

[Show `reports/handcheck_result.md` with the 20/20 line, then the Oracle run order in `oracle/README_oracle.md`.]

"We recalculated 20 students from the raw files with a separate script: absences, low attendance, both sides of a tie, a failed paper, and the 40, 50, and 90 boundaries. All 20 match the pipeline. The same rules were mirrored in SQLite because Oracle is not installed in this workspace. On a machine with Oracle 19c or XE, `oracle/run_all.sql` loads the data, runs `sp_compute_results`, and checks those 20 students again. The files to hand in are the quality report, the low-attendance list, the topper list, and this dashboard."

[End on the overview page.]
