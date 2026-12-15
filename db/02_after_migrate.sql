-- EVSU-VMS MySQL 8: STEP 2 of 2. Run as root AFTER `manage.py migrate`.
-- Safe to re-run (drops/recreates the objects it owns).

USE evsu_vms;

-- ---------------------------------------------------------------- audit log
CREATE TABLE IF NOT EXISTS evsu_vms_audit.audit_log (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  table_name VARCHAR(64)  NOT NULL,
  action     ENUM('INSERT','UPDATE','DELETE') NOT NULL,
  row_id     BIGINT       NOT NULL,
  detail     VARCHAR(255) NULL,
  actor_id   BIGINT       NULL,                 -- Django user id when known
  db_user    VARCHAR(128) NOT NULL,
  changed_at DATETIME(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  INDEX idx_audit_table_time (table_name, changed_at)
) ENGINE=InnoDB;

DROP TRIGGER IF EXISTS trg_tally_ai;
DROP TRIGGER IF EXISTS trg_tally_au;
DROP TRIGGER IF EXISTS trg_tally_ad;
DROP TRIGGER IF EXISTS trg_user_au;
DROP FUNCTION  IF EXISTS fn_co2_grams;
DROP PROCEDURE IF EXISTS sp_add_tally;
DROP PROCEDURE IF EXISTS sp_daily_report;

DELIMITER $$

-- ------------------------------------------------------------------ triggers
CREATE TRIGGER trg_tally_ai AFTER INSERT ON monitoring_tallyrecord FOR EACH ROW
BEGIN
  INSERT INTO evsu_vms_audit.audit_log (table_name, action, row_id, detail, actor_id, db_user)
  VALUES ('monitoring_tallyrecord', 'INSERT', NEW.id,
          CONCAT('total=', NEW.c1+NEW.c2+NEW.c3+NEW.c4+NEW.c5+NEW.c6),
          NEW.created_by_id, USER());
END$$

CREATE TRIGGER trg_tally_au AFTER UPDATE ON monitoring_tallyrecord FOR EACH ROW
BEGIN
  INSERT INTO evsu_vms_audit.audit_log (table_name, action, row_id, detail, actor_id, db_user)
  VALUES ('monitoring_tallyrecord', 'UPDATE', NEW.id,
          CONCAT('total ', OLD.c1+OLD.c2+OLD.c3+OLD.c4+OLD.c5+OLD.c6, ' -> ',
                           NEW.c1+NEW.c2+NEW.c3+NEW.c4+NEW.c5+NEW.c6),
          NEW.created_by_id, USER());
END$$

CREATE TRIGGER trg_tally_ad AFTER DELETE ON monitoring_tallyrecord FOR EACH ROW
BEGIN
  INSERT INTO evsu_vms_audit.audit_log (table_name, action, row_id, detail, actor_id, db_user)
  VALUES ('monitoring_tallyrecord', 'DELETE', OLD.id,
          CONCAT('deleted record of ', OLD.date, ' ', OLD.period,
                 ', total=', OLD.c1+OLD.c2+OLD.c3+OLD.c4+OLD.c5+OLD.c6),
          OLD.created_by_id, USER());
END$$

-- Only log security-relevant account changes (not every last_login update)
CREATE TRIGGER trg_user_au AFTER UPDATE ON accounts_user FOR EACH ROW
BEGIN
  IF NOT (OLD.role <=> NEW.role AND OLD.is_active <=> NEW.is_active
          AND OLD.is_superuser <=> NEW.is_superuser AND OLD.password <=> NEW.password) THEN
    INSERT INTO evsu_vms_audit.audit_log (table_name, action, row_id, detail, db_user)
    VALUES ('accounts_user', 'UPDATE', NEW.id,
            CONCAT('role ', OLD.role, '->', NEW.role,
                   '; active ', OLD.is_active, '->', NEW.is_active,
                   IF(OLD.password <=> NEW.password, '', '; password changed')),
            USER());
  END IF;
END$$

-- ----------------------------------------------------------------- function
-- Same factors as monitoring/constants.py (g/km x 0.6 km, rounded). Type 1 emits 0.
CREATE FUNCTION fn_co2_grams(c2 INT, c3 INT, c4 INT, c5 INT, c6 INT) RETURNS BIGINT
DETERMINISTIC NO SQL
BEGIN
  RETURN c2*50 + c3*60 + c4*72 + c5*102 + c6*144;
END$$

-- ------------------------------------------------------ stored procedures
-- Validated, transactional insert (used to demo atomicity / error handling).
CREATE PROCEDURE sp_add_tally(
  IN p_date DATE, IN p_period VARCHAR(40), IN p_start TIME,
  IN p_c1 INT, IN p_c2 INT, IN p_c3 INT, IN p_c4 INT, IN p_c5 INT, IN p_c6 INT,
  IN p_user_id BIGINT)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  IF p_date IS NULL OR p_period IS NULL OR CHAR_LENGTH(TRIM(p_period)) = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'date and period are required';
  END IF;
  IF LEAST(p_c1,p_c2,p_c3,p_c4,p_c5,p_c6) < 0 OR GREATEST(p_c1,p_c2,p_c3,p_c4,p_c5,p_c6) > 100000 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'each count must be between 0 and 100000';
  END IF;

  START TRANSACTION;
    INSERT INTO monitoring_tallyrecord
      (date, period, start_time, c1, c2, c3, c4, c5, c6, created_by_id, created_at, updated_at)
    VALUES
      (p_date, p_period, p_start, p_c1, p_c2, p_c3, p_c4, p_c5, p_c6, p_user_id, NOW(6), NOW(6));
  COMMIT;
END$$

CREATE PROCEDURE sp_daily_report(IN p_from DATE, IN p_to DATE)
BEGIN
  SELECT * FROM v_daily_report WHERE `date` BETWEEN p_from AND p_to ORDER BY `date`;
END$$

DELIMITER ;

-- --------------------------------------------------------------------- views
-- JOIN view: each record with its encoder, totals and CO2.
CREATE OR REPLACE VIEW v_tally_summary AS
SELECT t.id, t.date, t.period, t.start_time,
       (t.c1+t.c2+t.c3+t.c4+t.c5+t.c6)        AS total_vehicles,
       fn_co2_grams(t.c2,t.c3,t.c4,t.c5,t.c6) AS co2_grams,
       u.username                              AS encoded_by
FROM monitoring_tallyrecord t
LEFT JOIN accounts_user u ON u.id = t.created_by_id;

-- Aggregation + window functions: daily totals, running total, busiest-day rank.
CREATE OR REPLACE VIEW v_daily_report AS
SELECT d.date, d.vehicles, d.co2_grams,
       SUM(d.vehicles) OVER (ORDER BY d.date)                AS running_total,
       RANK()          OVER (ORDER BY d.vehicles DESC)       AS busiest_rank
FROM (SELECT date, SUM(total_vehicles) AS vehicles, SUM(co2_grams) AS co2_grams
      FROM v_tally_summary GROUP BY date) AS d;

-- ---------------------------------------------------- privileges (needs tables)
GRANT SELECT ON evsu_vms.v_tally_summary TO 'role_viewer';
GRANT SELECT ON evsu_vms.v_daily_report  TO 'role_viewer';

GRANT SELECT, INSERT, UPDATE ON evsu_vms.monitoring_tallyrecord TO 'role_staff';
GRANT SELECT ON evsu_vms.v_tally_summary TO 'role_staff';
GRANT SELECT ON evsu_vms.v_daily_report  TO 'role_staff';
GRANT EXECUTE ON PROCEDURE evsu_vms.sp_add_tally    TO 'role_staff';
GRANT EXECUTE ON PROCEDURE evsu_vms.sp_daily_report TO 'role_staff';

-- GRANT / REVOKE demo for the presentation
GRANT DELETE ON evsu_vms.monitoring_tallyrecord TO 'role_staff';
REVOKE DELETE ON evsu_vms.monitoring_tallyrecord FROM 'role_staff';

-- Show the result:
--   SHOW GRANTS FOR 'evsu_staff'@'localhost'  USING 'role_staff';
--   SHOW GRANTS FOR 'evsu_viewer'@'localhost' USING 'role_viewer';
