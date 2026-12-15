# Insights summary

Figures in this note come from `data/clean/student_summary.csv` and `data/clean/fact_marks.csv` after `src/clean_and_merge.py`. They are not illustrative placeholders.

## Snapshot

- Students: 150
- Overall pass: 103 (68.67%)
- Overall fail: 47
- Average percentage: 65.30
- Average attendance: 85.93%
- Low attendance (below 75%): 18
- Pearson correlation of attendance % and marks %: -0.008

## Insights

1. **The overall pass rate is 68.67%.** 103 of 150 students passed every subject. The pass mark is 40 on each paper, and an absence is a fail in that subject even though the stored mark is 0. Average percentage across the cohort is 65.30.

2. **Section results are uneven.** Class 10 section E has the highest pass rate at 90.00% (9 of 10). Class 11 section E is lowest at 40.00% (4 of 10).

3. **Class rank 1 is tied in two classes.** Dense rank keeps both students when the totals match. Class 10 is shared by STU001 and STU002 at 561. Class 11 is shared by STU051 and STU052 at 480.

| Class | Student | Name | Total | Percentage | Grade |
| --- | --- | --- | --- | --- | --- |
| 10 | STU001 | Arjun Agarwal | 561 | 93.50 | A+ |
| 10 | STU002 | Karan Pillai | 561 | 93.50 | A+ |
| 11 | STU051 | Priya Iyer | 480 | 80.00 | A |
| 11 | STU052 | Nikhil Sharma | 480 | 80.00 | A |
| 12 | STU140 | Nikhil Kapoor | 485 | 80.83 | A |

4. **Three tie groups exist, which is why rank cannot be a simple sort.** A third tie sits in class 10 at 420 (rank 17): STU011 and STU012.

| Class | Total | Rank | Students |
| --- | --- | --- | --- |
| 10 | 561 | 1 | STU001, STU002 |
| 10 | 420 | 17 | STU011, STU012 |
| 11 | 480 | 1 | STU051, STU052 |

5. **Attendance shows almost no relationship with marks in this dataset.** The 18 students below 75% attendance average 64.46%, against 65.42% for everyone else. 7 of those 18 low-attendance students also fail overall. The Pearson correlation between attendance percentage and marks percentage is -0.008, which is effectively zero. The dataset is synthetic, so this reflects how it was generated rather than a real-world finding; treat low attendance as a risk flag for follow-up, not as proof that absence lowers marks.

6. **Computer Science is the weakest subject.** Its average mark is 63.43, with 11 failures (absence or a mark under 40). Social Studies is strongest, with an average of 67.75.

7. **46 students fail overall even though their percentage is at least 40.** They land in grade D or above on the total, then fail the year because one subject is absent or under 40. 25 students have at least one absent paper. A dashboard that shows only the overall percentage will hide these cases.

8. **Grade mass sits in the middle bands.** Counts are in the table below. The attendance bands below show no clear trend between attendance and average percentage, consistent with insight 5.

| Grade | Students |
| --- | --- |
| A+ | 3 |
| A | 3 |
| B+ | 42 |
| B | 61 |
| C | 30 |
| D | 10 |
| F | 1 |

| Attendance band | Students | Average percentage |
| --- | --- | --- |
| Below 75 | 18 | 64.46 |
| 75 to 84 | 40 | 65.83 |
| 85 to 94 | 58 | 66.04 |
| 95 and above | 34 | 63.87 |

## Section pass rates

| Class | Section | Students | Pass rate % | Average percentage |
| --- | --- | --- | --- | --- |
| 10 | A | 10 | 70.00 | 69.03 |
| 10 | B | 10 | 70.00 | 64.40 |
| 10 | C | 10 | 60.00 | 64.83 |
| 10 | D | 10 | 60.00 | 67.00 |
| 10 | E | 10 | 90.00 | 69.37 |
| 11 | A | 10 | 70.00 | 66.27 |
| 11 | B | 10 | 60.00 | 60.08 |
| 11 | C | 10 | 80.00 | 63.85 |
| 11 | D | 10 | 60.00 | 62.87 |
| 11 | E | 10 | 40.00 | 61.80 |
| 12 | A | 10 | 80.00 | 67.03 |
| 12 | B | 10 | 80.00 | 65.92 |
| 12 | C | 10 | 70.00 | 64.35 |
| 12 | D | 10 | 70.00 | 66.48 |
| 12 | E | 10 | 70.00 | 66.27 |

## Subject averages

| Subject | Average marks | Failures | Absences |
| --- | --- | --- | --- |
| Computer Science | 63.43 | 11 | 6 |
| English | 64.39 | 10 | 6 |
| Hindi | 66.43 | 7 | 3 |
| Mathematics | 64.07 | 11 | 4 |
| Science | 65.74 | 8 | 4 |
| Social Studies | 67.75 | 8 | 4 |

## Recommendations

- Review the 18 students on `outputs/low_attendance_list.csv` before the next term. 7 of them are already failing, so the list is an intervention list rather than a report of attendance alone.
- Publish subject failures next to the overall grade. 46 students look acceptable on percentage and still fail the rule that every subject must be passed.
- Give Computer Science extra practice time. It produces the lowest average and 11 failures.
- Keep dense rank in the published topper list. Class 10 and class 11 each have two students on rank 1, and class 10 has another shared total at rank 17.
- Use the class 11 section E pass rate (40.00%) as the first section review, and use class 10 section E (90.00%) as the comparison group.
