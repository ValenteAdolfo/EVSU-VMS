-- EVSU-VMS MySQL 8: STEP 1 of 2. Run as root, BEFORE `manage.py migrate`.
-- Replace every CHANGE_ME_* password first.

CREATE DATABASE IF NOT EXISTS evsu_vms       CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS evsu_vms_audit CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
-- The audit log lives in its OWN schema so the web app can read it but never edit/delete it.

CREATE USER IF NOT EXISTS 'evsu_migrator'@'localhost' IDENTIFIED BY 'CHANGE_ME_1';
CREATE USER IF NOT EXISTS 'evsu_app'@'localhost'      IDENTIFIED BY 'CHANGE_ME_2';
CREATE USER IF NOT EXISTS 'evsu_staff'@'localhost'    IDENTIFIED BY 'CHANGE_ME_3';
CREATE USER IF NOT EXISTS 'evsu_viewer'@'localhost'   IDENTIFIED BY 'CHANGE_ME_4';

CREATE ROLE IF NOT EXISTS 'role_app', 'role_staff', 'role_viewer';

-- Admin/migration account: full control of both schemas (DDL, triggers, routines).
-- Granted directly (not via a role) because triggers/views/procedures run with the
-- definer's own privileges.
GRANT ALL PRIVILEGES ON evsu_vms.*       TO 'evsu_migrator'@'localhost';
GRANT ALL PRIVILEGES ON evsu_vms_audit.* TO 'evsu_migrator'@'localhost';

-- Django at runtime: data access + run procedures. No DDL, no DROP, audit is read-only.
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON evsu_vms.*       TO 'role_app';
GRANT SELECT                                  ON evsu_vms_audit.* TO 'role_app';
GRANT 'role_app' TO 'evsu_app'@'localhost';

GRANT 'role_staff'  TO 'evsu_staff'@'localhost';
GRANT 'role_viewer' TO 'evsu_viewer'@'localhost';
SET DEFAULT ROLE ALL TO 'evsu_app'@'localhost', 'evsu_staff'@'localhost', 'evsu_viewer'@'localhost';
