-- Analytical queries for the class-results review.
-- Run after sp_compute_results. Each query is independent.

SET DEFINE OFF
SET PAGESIZE 200
SET LINESIZE 200

-- 1. Top 3 totals in each class. Dense rank keeps every student who ties for 1st, 2nd, or 3rd.
SELECT class_name, rank_in_class, student_id, total_marks, percentage, grade, pass_fail
  FROM student_result
 WHERE rank_in_class <= 3
 ORDER BY class_name, rank_in_class, student_id;

-- 2. Pass rate by class and section.
SELECT class_name, section_name, student_count, pass_count, pass_rate_pct, avg_percentage
  FROM vw_class_pass_rate
 ORDER BY class_name, section_name;

-- 3. Students below the 75% attendance threshold.
SELECT student_id, student_name, class_name, section_name, attendance_pct, marks_percentage, pass_fail
  FROM vw_low_attendance
 ORDER BY attendance_pct, student_id;

-- 4. Subject-wise failure counts, including absences as failures.
SELECT subject_name, avg_marks, pass_count, fail_count, absent_count
  FROM vw_subject_avg
 ORDER BY fail_count DESC, subject_name;

-- 5. Average marks percentage inside each attendance band.
SELECT attendance_band,
       COUNT(*) AS student_count,
       ROUND(AVG(marks_percentage), 2) AS avg_marks_percentage,
       ROUND(AVG(attendance_pct), 2) AS avg_attendance_pct
  FROM vw_attendance_vs_marks
 GROUP BY attendance_band
 ORDER BY MIN(attendance_pct);

-- 6. Grade distribution by class.
SELECT class_name, grade, COUNT(*) AS student_count
  FROM student_result
 GROUP BY class_name, grade
 ORDER BY class_name, grade;

-- 7. Section toppers, including every student who shares the section maximum.
SELECT student_id, student_name, class_name, section_name, total_marks, percentage, grade, topper_level
  FROM vw_toppers
 WHERE topper_level IN ('SECTION', 'CLASS_AND_SECTION')
 ORDER BY class_name, section_name, student_id;

-- 8. Overall failures whose percentage is still at least 40.
-- These students cleared the overall band but failed at least one subject or were absent.
SELECT student_id, class_name, section_name, percentage, grade, absent_subject_count
  FROM student_result
 WHERE pass_fail = 'Fail'
   AND percentage >= 40
 ORDER BY percentage DESC, student_id;

-- 9. Pass rate by gender.
SELECT ds.gender,
       COUNT(*) AS student_count,
       SUM(CASE WHEN sr.pass_fail = 'Pass' THEN 1 ELSE 0 END) AS pass_count,
       ROUND(AVG(sr.percentage), 2) AS avg_percentage
  FROM student_result sr
  JOIN dim_student ds ON ds.student_id = sr.student_id
 GROUP BY ds.gender
 ORDER BY ds.gender;

-- 10. Month-wise attendance across the school.
SELECT month_key,
       COUNT(*) AS student_rows,
       SUM(classes_held) AS classes_held,
       SUM(classes_attended) AS classes_attended,
       ROUND(SUM(classes_attended) / SUM(classes_held) * 100, 2) AS attendance_pct
  FROM fact_attendance
 GROUP BY month_key
 ORDER BY month_key;

-- 11. Students with at least one absent subject.
SELECT ds.student_id,
       ds.student_name,
       ds.class_name,
       ds.section_name,
       sr.absent_subject_count,
       sr.percentage,
       sr.pass_fail
  FROM student_result sr
  JOIN dim_student ds ON ds.student_id = sr.student_id
 WHERE sr.absent_subject_count > 0
 ORDER BY sr.absent_subject_count DESC, ds.student_id;

-- 12. Tied totals inside a class. More than one student shares the rank.
SELECT class_name, total_marks, rank_in_class, COUNT(*) AS tied_students,
       LISTAGG(student_id, ', ') WITHIN GROUP (ORDER BY student_id) AS student_ids
  FROM student_result
 GROUP BY class_name, total_marks, rank_in_class
HAVING COUNT(*) > 1
 ORDER BY class_name, rank_in_class;

-- 13. Class toppers only (dense rank 1, so ties stay together).
SELECT class_name, student_id, total_marks, percentage, grade, rank_in_class
  FROM student_result
 WHERE rank_in_class = 1
 ORDER BY class_name, student_id;

-- 14. Students who are both below 75% attendance and an overall fail.
SELECT student_id, class_name, section_name, attendance_pct, percentage, grade
  FROM student_result
 WHERE low_attendance_flag = 1
   AND pass_fail = 'Fail'
 ORDER BY attendance_pct, student_id;
