-- Grade function and the result procedure.
-- Run after 02_load.sql. Then execute sp_compute_results (see run_all.sql).

SET DEFINE OFF
SET SERVEROUTPUT ON SIZE UNLIMITED
WHENEVER SQLERROR EXIT SQL.SQLCODE

CREATE OR REPLACE FUNCTION fn_get_grade (p_percentage IN NUMBER)
RETURN VARCHAR2
DETERMINISTIC
IS
BEGIN
  IF p_percentage IS NULL THEN
    RETURN NULL;
  ELSIF p_percentage >= 90 THEN
    RETURN 'A+';
  ELSIF p_percentage >= 80 THEN
    RETURN 'A';
  ELSIF p_percentage >= 70 THEN
    RETURN 'B+';
  ELSIF p_percentage >= 60 THEN
    RETURN 'B';
  ELSIF p_percentage >= 50 THEN
    RETURN 'C';
  ELSIF p_percentage >= 40 THEN
    RETURN 'D';
  ELSE
    RETURN 'F';
  END IF;
END fn_get_grade;
/

CREATE OR REPLACE PROCEDURE sp_compute_results
IS
  -- One student at a time, matching the academic calculation used in Python.
  CURSOR c_students IS
    SELECT student_id, class_name, section_name
    FROM dim_student
    ORDER BY student_id;

  v_total      NUMBER;
  v_max        NUMBER;
  v_absent     NUMBER;
  v_passed     NUMBER;
  v_subjects   NUMBER;
  v_held       NUMBER;
  v_attended   NUMBER;
  v_percentage NUMBER;
  v_attendance NUMBER;
  v_grade      VARCHAR2(2);
  v_pass_fail  VARCHAR2(4);
  v_low        NUMBER;
BEGIN
  DELETE FROM student_result;

  FOR r_student IN c_students LOOP
    SELECT NVL(SUM(fm.marks_obtained), 0),
           NVL(SUM(ds.max_marks), 0),
           NVL(SUM(fm.is_absent), 0),
           NVL(SUM(CASE
                     WHEN fm.is_absent = 0 AND fm.marks_obtained >= ds.pass_marks THEN 1
                     ELSE 0
                   END), 0),
           COUNT(*)
      INTO v_total, v_max, v_absent, v_passed, v_subjects
      FROM fact_marks fm
      JOIN dim_subject ds ON ds.subject_id = fm.subject_id
     WHERE fm.student_id = r_student.student_id;

    SELECT NVL(SUM(classes_held), 0),
           NVL(SUM(classes_attended), 0)
      INTO v_held, v_attended
      FROM fact_attendance
     WHERE student_id = r_student.student_id;

    IF v_subjects = 0 OR v_max = 0 THEN
      RAISE_APPLICATION_ERROR(-20001, 'No marks for ' || r_student.student_id);
    END IF;
    IF v_held = 0 THEN
      RAISE_APPLICATION_ERROR(-20002, 'No attendance for ' || r_student.student_id);
    END IF;

    v_percentage := ROUND(v_total / v_max * 100, 2);
    v_attendance := ROUND(v_attended / v_held * 100, 2);
    v_grade := fn_get_grade(v_percentage);

    IF v_passed = v_subjects THEN
      v_pass_fail := 'Pass';
    ELSE
      v_pass_fail := 'Fail';
    END IF;

    -- Threshold is 75, the same config value used by the Python pipeline.
    IF v_attendance < 75 THEN
      v_low := 1;
    ELSE
      v_low := 0;
    END IF;

    INSERT INTO student_result (
      student_id, class_name, section_name, total_marks, max_total,
      percentage, grade, pass_fail, rank_in_class, classes_held,
      classes_attended, attendance_pct, low_attendance_flag, absent_subject_count
    ) VALUES (
      r_student.student_id, r_student.class_name, r_student.section_name,
      v_total, v_max, v_percentage, v_grade, v_pass_fail, NULL,
      v_held, v_attended, v_attendance, v_low, v_absent
    );

    IF v_absent > 0 THEN
      DBMS_OUTPUT.PUT_LINE(
        'ABSENT student=' || r_student.student_id || ' subjects=' || v_absent
      );
    END IF;
    IF v_low = 1 THEN
      DBMS_OUTPUT.PUT_LINE(
        'LOW_ATTENDANCE student=' || r_student.student_id || ' pct=' || TO_CHAR(v_attendance)
      );
    END IF;
  END LOOP;

  -- Dense rank shares one rank when totals tie, then continues with the next integer.
  UPDATE student_result sr
     SET rank_in_class = (
       SELECT ranked.rnk
         FROM (
           SELECT student_id,
                  DENSE_RANK() OVER (
                    PARTITION BY class_name
                    ORDER BY total_marks DESC
                  ) AS rnk
             FROM student_result
         ) ranked
        WHERE ranked.student_id = sr.student_id
     );

  COMMIT;
  DBMS_OUTPUT.PUT_LINE('sp_compute_results committed.');
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    DBMS_OUTPUT.PUT_LINE('sp_compute_results failed: ' || SQLERRM);
    RAISE;
END sp_compute_results;
/

PROMPT Function and procedure compiled.
SHOW ERRORS FUNCTION fn_get_grade
SHOW ERRORS PROCEDURE sp_compute_results
