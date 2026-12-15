-- Full Oracle run order from the oracle directory.
-- sqlplus user/password@localhost/XEPDB1 @run_all.sql

SET DEFINE OFF
SET SERVEROUTPUT ON SIZE UNLIMITED
WHENEVER SQLERROR EXIT SQL.SQLCODE

@@01_ddl.sql
@@02_load.sql
@@03_procedures.sql

BEGIN
  sp_compute_results;
END;
/

@@04_views.sql
@@02b_expected.sql
@@06_validation.sql

PROMPT Oracle pipeline finished. Run 05_queries.sql for the analytical listing.
