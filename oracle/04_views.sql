-- Dashboard views. Run after sp_compute_results has filled STUDENT_RESULT.
-- Low-attendance threshold is 75, matching src/business_rules.py.

SET DEFINE OFF
WHENEVER SQLERROR EXIT SQL.SQLCODE

CREATE OR REPLACE VIEW vw_class_pass_rate AS
SELECT class_name,
       section_name,
       COUNT(*) AS student_count,
       SUM(CASE WHEN pass_fail = 'Pass' THEN 1 ELSE 0 END) AS pass_count,
       ROUND(
         SUM(CASE WHEN pass_fail = 'Pass' THEN 1 ELSE 0 END) / COUNT(*) * 100,
         2
       ) AS pass_rate_pct,
       ROUND(AVG(percentage), 2) AS avg_percentage,
       ROUND(AVG(attendance_pct), 2) AS avg_attendance_pct
  FROM student_result
 GROUP BY class_name, section_name;

CREATE OR REPLACE VIEW vw_toppers AS
SELECT student_id,
       student_name,
       class_name,
       section_name,
       total_marks,
       percentage,
       grade,
       rank_in_class,
       CASE
         WHEN total_marks = class_max AND total_marks = section_max THEN 'CLASS_AND_SECTION'
         WHEN total_marks = class_max THEN 'CLASS'
         ELSE 'SECTION'
       END AS topper_level
  FROM (
    SELECT sr.student_id,
           ds.student_name,
           sr.class_name,
           sr.section_name,
           sr.total_marks,
           sr.percentage,
           sr.grade,
           sr.rank_in_class,
           MAX(sr.total_marks) OVER (PARTITION BY sr.class_name) AS class_max,
           MAX(sr.total_marks) OVER (
             PARTITION BY sr.class_name, sr.section_name
           ) AS section_max
      FROM student_result sr
      JOIN dim_student ds ON ds.student_id = sr.student_id
  )
 WHERE total_marks = class_max
    OR total_marks = section_max;

CREATE OR REPLACE VIEW vw_low_attendance AS
SELECT sr.student_id,
       ds.student_name,
       sr.class_name,
       sr.section_name,
       sr.attendance_pct,
       sr.classes_held,
       sr.classes_attended,
       sr.percentage AS marks_percentage,
       sr.grade,
       sr.pass_fail
  FROM student_result sr
  JOIN dim_student ds ON ds.student_id = sr.student_id
 WHERE sr.attendance_pct < 75;

CREATE OR REPLACE VIEW vw_subject_avg AS
SELECT ds.subject_id,
       ds.subject_name,
       ROUND(AVG(fm.marks_obtained), 2) AS avg_marks,
       SUM(CASE
             WHEN fm.is_absent = 0 AND fm.marks_obtained >= ds.pass_marks THEN 1
             ELSE 0
           END) AS pass_count,
       SUM(CASE
             WHEN fm.is_absent = 1 OR fm.marks_obtained < ds.pass_marks THEN 1
             ELSE 0
           END) AS fail_count,
       SUM(fm.is_absent) AS absent_count
  FROM fact_marks fm
  JOIN dim_subject ds ON ds.subject_id = fm.subject_id
 GROUP BY ds.subject_id, ds.subject_name;

CREATE OR REPLACE VIEW vw_grade_distribution AS
SELECT grade,
       COUNT(*) AS student_count
  FROM student_result
 GROUP BY grade;

CREATE OR REPLACE VIEW vw_attendance_vs_marks AS
SELECT student_id,
       class_name,
       section_name,
       attendance_pct,
       percentage AS marks_percentage,
       grade,
       pass_fail,
       CASE
         WHEN attendance_pct < 75 THEN 'Below 75'
         WHEN attendance_pct < 85 THEN '75 to 84'
         WHEN attendance_pct < 95 THEN '85 to 94'
         ELSE '95 and above'
       END AS attendance_band
  FROM student_result;

PROMPT Views created.
