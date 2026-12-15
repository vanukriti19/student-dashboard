-- Student Performance and Attendance Dashboard
-- Oracle 19c / XE compatible DDL.
-- Run this file first. It drops and recreates the star schema.

SET DEFINE OFF
WHENEVER SQLERROR EXIT SQL.SQLCODE

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE student_result CASCADE CONSTRAINTS';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE expected_result CASCADE CONSTRAINTS';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE fact_attendance CASCADE CONSTRAINTS';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE fact_marks CASCADE CONSTRAINTS';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE dim_student CASCADE CONSTRAINTS';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

BEGIN
  EXECUTE IMMEDIATE 'DROP TABLE dim_subject CASCADE CONSTRAINTS';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

BEGIN
  EXECUTE IMMEDIATE 'DROP FUNCTION fn_get_grade';
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE != -4043 THEN RAISE; END IF;
END;
/

CREATE TABLE dim_student (
  student_id    VARCHAR2(10)  NOT NULL,
  student_name  VARCHAR2(80)  NOT NULL,
  class_name    VARCHAR2(10)  NOT NULL,
  section_name  VARCHAR2(5)   NOT NULL,
  gender        CHAR(1)       NOT NULL,
  CONSTRAINT pk_dim_student PRIMARY KEY (student_id),
  CONSTRAINT ck_dim_student_gender CHECK (gender IN ('M', 'F'))
);

CREATE TABLE dim_subject (
  subject_id    VARCHAR2(10)  NOT NULL,
  subject_name  VARCHAR2(40)  NOT NULL,
  max_marks     NUMBER(3)     NOT NULL,
  pass_marks    NUMBER(3)     NOT NULL,
  CONSTRAINT pk_dim_subject PRIMARY KEY (subject_id),
  CONSTRAINT ck_dim_subject_max CHECK (max_marks BETWEEN 1 AND 100),
  CONSTRAINT ck_dim_subject_pass CHECK (pass_marks BETWEEN 0 AND max_marks)
);

CREATE TABLE fact_marks (
  student_id          VARCHAR2(10)  NOT NULL,
  subject_id          VARCHAR2(10)  NOT NULL,
  marks_obtained      NUMBER(3)     NOT NULL,
  is_absent           NUMBER(1)     NOT NULL,
  is_mark_corrected   NUMBER(1)     NOT NULL,
  raw_marks_value     VARCHAR2(20),
  CONSTRAINT pk_fact_marks PRIMARY KEY (student_id, subject_id),
  CONSTRAINT fk_fact_marks_student FOREIGN KEY (student_id) REFERENCES dim_student (student_id),
  CONSTRAINT fk_fact_marks_subject FOREIGN KEY (subject_id) REFERENCES dim_subject (subject_id),
  CONSTRAINT ck_fact_marks_range CHECK (marks_obtained BETWEEN 0 AND 100),
  CONSTRAINT ck_fact_marks_absent CHECK (is_absent IN (0, 1)),
  CONSTRAINT ck_fact_marks_corrected CHECK (is_mark_corrected IN (0, 1))
);

CREATE TABLE fact_attendance (
  student_id        VARCHAR2(10) NOT NULL,
  month_key         VARCHAR2(7)  NOT NULL,
  classes_held      NUMBER(3)    NOT NULL,
  classes_attended  NUMBER(3)    NOT NULL,
  was_capped        NUMBER(1)    NOT NULL,
  CONSTRAINT pk_fact_attendance PRIMARY KEY (student_id, month_key),
  CONSTRAINT fk_fact_attendance_student FOREIGN KEY (student_id) REFERENCES dim_student (student_id),
  CONSTRAINT ck_fact_attendance_held CHECK (classes_held > 0),
  CONSTRAINT ck_fact_attendance_attended CHECK (classes_attended >= 0),
  CONSTRAINT ck_fact_attendance_cap CHECK (classes_attended <= classes_held),
  CONSTRAINT ck_fact_attendance_flag CHECK (was_capped IN (0, 1))
);

CREATE TABLE student_result (
  student_id            VARCHAR2(10) NOT NULL,
  class_name            VARCHAR2(10) NOT NULL,
  section_name          VARCHAR2(5)  NOT NULL,
  total_marks           NUMBER(6)    NOT NULL,
  max_total             NUMBER(6)    NOT NULL,
  percentage            NUMBER(5,2)  NOT NULL,
  grade                 VARCHAR2(2)  NOT NULL,
  pass_fail             VARCHAR2(4)  NOT NULL,
  rank_in_class         NUMBER(4),
  classes_held          NUMBER(5)    NOT NULL,
  classes_attended      NUMBER(5)    NOT NULL,
  attendance_pct        NUMBER(5,2)  NOT NULL,
  low_attendance_flag   NUMBER(1)    NOT NULL,
  absent_subject_count  NUMBER(2)    NOT NULL,
  CONSTRAINT pk_student_result PRIMARY KEY (student_id),
  CONSTRAINT fk_student_result_student FOREIGN KEY (student_id) REFERENCES dim_student (student_id),
  CONSTRAINT ck_student_result_pct CHECK (percentage BETWEEN 0 AND 100),
  CONSTRAINT ck_student_result_grade CHECK (grade IN ('A+', 'A', 'B+', 'B', 'C', 'D', 'F')),
  CONSTRAINT ck_student_result_pass CHECK (pass_fail IN ('Pass', 'Fail')),
  CONSTRAINT ck_student_result_rank CHECK (rank_in_class IS NULL OR rank_in_class > 0),
  CONSTRAINT ck_student_result_att CHECK (attendance_pct BETWEEN 0 AND 100),
  CONSTRAINT ck_student_result_low CHECK (low_attendance_flag IN (0, 1)),
  CONSTRAINT ck_student_result_held CHECK (classes_held > 0),
  CONSTRAINT ck_student_result_attended CHECK (classes_attended BETWEEN 0 AND classes_held)
);

-- Python pipeline output, loaded so 06_validation.sql can cross-check the procedure.
CREATE TABLE expected_result (
  student_id            VARCHAR2(10) NOT NULL,
  student_name          VARCHAR2(80) NOT NULL,
  class_name            VARCHAR2(10) NOT NULL,
  section_name          VARCHAR2(5)  NOT NULL,
  total_marks           NUMBER(6)    NOT NULL,
  max_total             NUMBER(6)    NOT NULL,
  percentage            NUMBER(5,2)  NOT NULL,
  grade                 VARCHAR2(2)  NOT NULL,
  pass_fail             VARCHAR2(4)  NOT NULL,
  rank_in_class         NUMBER(4)    NOT NULL,
  classes_held          NUMBER(5)    NOT NULL,
  classes_attended      NUMBER(5)    NOT NULL,
  attendance_pct        NUMBER(5,2)  NOT NULL,
  low_attendance_flag   NUMBER(1)    NOT NULL,
  absent_subject_count  NUMBER(2)    NOT NULL,
  CONSTRAINT pk_expected_result PRIMARY KEY (student_id)
);

CREATE INDEX ix_dim_student_class ON dim_student (class_name, section_name);
CREATE INDEX ix_fact_marks_subject ON fact_marks (subject_id);
CREATE INDEX ix_fact_attendance_month ON fact_attendance (month_key);
CREATE INDEX ix_student_result_class ON student_result (class_name, section_name);
CREATE INDEX ix_student_result_grade ON student_result (grade);
CREATE INDEX ix_student_result_low ON student_result (low_attendance_flag);

PROMPT DDL complete.
