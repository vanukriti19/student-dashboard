-- Cross-check the procedure against the Python pipeline and the 20 hand-check students.
-- EXPECTED_RESULT is loaded by 02b_expected.sql.

SET DEFINE OFF
SET SERVEROUTPUT ON SIZE UNLIMITED
WHENEVER SQLERROR EXIT SQL.SQLCODE

PROMPT Row counts
SELECT 'dim_student' AS table_name, COUNT(*) AS row_count FROM dim_student
UNION ALL
SELECT 'dim_subject', COUNT(*) FROM dim_subject
UNION ALL
SELECT 'fact_marks', COUNT(*) FROM fact_marks
UNION ALL
SELECT 'fact_attendance', COUNT(*) FROM fact_attendance
UNION ALL
SELECT 'student_result', COUNT(*) FROM student_result
UNION ALL
SELECT 'expected_result', COUNT(*) FROM expected_result;

PROMPT Students missing a result row
SELECT student_id
  FROM dim_student
 MINUS
SELECT student_id
  FROM student_result;

PROMPT Result rows that differ from the Python summary
SELECT student_id, total_marks, percentage, grade, pass_fail, rank_in_class,
       attendance_pct, low_attendance_flag, absent_subject_count
  FROM student_result
 MINUS
SELECT student_id, total_marks, percentage, grade, pass_fail, rank_in_class,
       attendance_pct, low_attendance_flag, absent_subject_count
  FROM expected_result;

PROMPT Hand-check students (manual sample of 20)
SELECT sr.student_id,
       sr.total_marks,
       sr.percentage,
       sr.grade,
       sr.rank_in_class,
       sr.pass_fail,
       sr.attendance_pct,
       sr.low_attendance_flag,
       CASE
         WHEN sr.total_marks = er.total_marks
          AND sr.percentage = er.percentage
          AND sr.grade = er.grade
          AND sr.rank_in_class = er.rank_in_class
          AND sr.pass_fail = er.pass_fail
          AND sr.attendance_pct = er.attendance_pct
          AND sr.low_attendance_flag = er.low_attendance_flag
         THEN 'MATCH'
         ELSE 'MISMATCH'
       END AS match_status
  FROM student_result sr
  JOIN expected_result er ON er.student_id = sr.student_id
 WHERE sr.student_id IN (
   'STU001', 'STU002', 'STU003', 'STU004', 'STU011', 'STU012', 'STU015',
   'STU020', 'STU025', 'STU030', 'STU040', 'STU041', 'STU053', 'STU060',
   'STU080', 'STU100', 'STU110', 'STU125', 'STU135', 'STU149'
 )
 ORDER BY sr.student_id;

DECLARE
  v_students   NUMBER;
  v_results    NUMBER;
  v_expected   NUMBER;
  v_marks      NUMBER;
  v_mismatch   NUMBER;
  v_null_rank  NUMBER;
  v_hand       NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_students FROM dim_student;
  SELECT COUNT(*) INTO v_results FROM student_result;
  SELECT COUNT(*) INTO v_expected FROM expected_result;
  SELECT COUNT(*) INTO v_marks FROM fact_marks;
  SELECT COUNT(*) INTO v_null_rank FROM student_result WHERE rank_in_class IS NULL;

  SELECT COUNT(*) INTO v_mismatch
    FROM (
      SELECT student_id, total_marks, percentage, grade, pass_fail, rank_in_class,
             attendance_pct, low_attendance_flag, absent_subject_count
        FROM student_result
      MINUS
      SELECT student_id, total_marks, percentage, grade, pass_fail, rank_in_class,
             attendance_pct, low_attendance_flag, absent_subject_count
        FROM expected_result
    );

  SELECT COUNT(*) INTO v_hand
    FROM student_result sr
    JOIN expected_result er ON er.student_id = sr.student_id
   WHERE sr.student_id IN (
     'STU001', 'STU002', 'STU003', 'STU004', 'STU011', 'STU012', 'STU015',
     'STU020', 'STU025', 'STU030', 'STU040', 'STU041', 'STU053', 'STU060',
     'STU080', 'STU100', 'STU110', 'STU125', 'STU135', 'STU149'
   )
     AND NOT (
       sr.total_marks = er.total_marks
       AND sr.percentage = er.percentage
       AND sr.grade = er.grade
       AND sr.rank_in_class = er.rank_in_class
       AND sr.pass_fail = er.pass_fail
       AND sr.attendance_pct = er.attendance_pct
       AND sr.low_attendance_flag = er.low_attendance_flag
     );

  DBMS_OUTPUT.PUT_LINE('students=' || v_students || ' results=' || v_results || ' expected=' || v_expected);
  DBMS_OUTPUT.PUT_LINE('fact_marks=' || v_marks || ' null_ranks=' || v_null_rank);
  DBMS_OUTPUT.PUT_LINE('result_mismatches=' || v_mismatch || ' handcheck_mismatches=' || v_hand);

  IF v_students <> v_results OR v_students <> v_expected THEN
    RAISE_APPLICATION_ERROR(-20011, 'Row counts differ across student, result, and expected tables');
  END IF;
  IF v_marks <> v_students * 6 THEN
    RAISE_APPLICATION_ERROR(-20012, 'Each student should have 6 subject rows');
  END IF;
  IF v_null_rank <> 0 OR v_mismatch <> 0 OR v_hand <> 0 THEN
    RAISE_APPLICATION_ERROR(-20013, 'Validation failed. See mismatch counts above.');
  END IF;
  DBMS_OUTPUT.PUT_LINE('Validation passed.');
END;
/
