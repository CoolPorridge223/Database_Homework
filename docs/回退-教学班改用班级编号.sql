-- 学业过程管理系统 | 撤销“教学班改用班级编号”，恢复数字班号和开放班级表
-- 班号取班级编号的末位数字。执行前请先备份。执行后请换回对应的旧版程序。
SET NAMES utf8mb4 COLLATE utf8mb4_0900_as_cs;
USE academic_process_v2;
SET @old_safe=@@SESSION.sql_safe_updates;
SET SESSION sql_safe_updates=0;
DROP PROCEDURE IF EXISTS 恢复班号;

DELIMITER $$

CREATE PROCEDURE 恢复班号()
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='教学班' AND column_name='班级编号') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班没有“班级编号”列，无需回退';
    END IF;
    IF EXISTS (SELECT 1 FROM 教学班 WHERE RIGHT(班级编号,1) NOT IN ('1','2','3','4','5','6','7','8','9'))
       OR EXISTS (SELECT 1 FROM 教学班 GROUP BY 课程编号,学期编号,RIGHT(班级编号,1) HAVING COUNT(*)>1) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '有班级编号的末位不是 1 至 9，或同一门课中末位重复，不能还原班号。数据未改动';
    END IF;
    DROP TRIGGER IF EXISTS tr_enroll_class_i;
    DROP TRIGGER IF EXISTS tr_enroll_class_u;
    DROP TRIGGER IF EXISTS tr_class_u;
    CREATE TABLE 教学班开放班级 (
        教学班编号 INT UNSIGNED NOT NULL,
        班级编号 VARCHAR(20) NOT NULL,
        PRIMARY KEY (教学班编号, 班级编号),
        CONSTRAINT fk_21_1 FOREIGN KEY (教学班编号) REFERENCES 教学班 (教学班编号) ON DELETE CASCADE,
        CONSTRAINT fk_21_2 FOREIGN KEY (班级编号) REFERENCES 行政班 (班级编号)
    ) ENGINE=InnoDB;
    INSERT INTO 教学班开放班级 (教学班编号, 班级编号) SELECT 教学班编号, 班级编号 FROM 教学班;
    ALTER TABLE 教学班 ADD COLUMN 班号 SMALLINT UNSIGNED NULL AFTER 教学班编号;
    UPDATE 教学班 SET 班号=RIGHT(班级编号,1);
    ALTER TABLE 教学班
        DROP FOREIGN KEY fk_10_4,
        DROP INDEX uk_10_1,
        DROP COLUMN 班级编号,
        MODIFY COLUMN 班号 SMALLINT UNSIGNED NOT NULL,
        ADD UNIQUE KEY uk_10_1 (课程编号, 学期编号, 班号),
        ADD CONSTRAINT ck_10_1 CHECK (班号 > 0);
END$$

DELIMITER ;

CALL 恢复班号();
DROP PROCEDURE 恢复班号;

DELIMITER $$

CREATE TRIGGER tr_class_u
BEFORE UPDATE ON 教学班 FOR EACH ROW
BEGIN
    IF NEW.教师编号<>OLD.教师编号 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '教学班任课教师固定，不能更换';
    END IF;
    IF NEW.学期编号<>OLD.学期编号 OR NEW.课程编号<>OLD.课程编号 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '换学期或课程请另建教学班';
    END IF;
    IF NEW.选课容量 < (SELECT COUNT(*) FROM 选课记录 WHERE 教学班编号=OLD.教学班编号 AND 退课时间 IS NULL)
       OR EXISTS (SELECT 1 FROM 排课记录 p JOIN 教室 r ON p.教室编号=r.教室编号
                  WHERE p.教学班编号=OLD.教学班编号 AND r.座位数<NEW.选课容量) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '容量不能低于已选人数或超过教室座位数';
    END IF;
END$$

CREATE TRIGGER tr_enroll_class_i
BEFORE INSERT ON 选课记录 FOR EACH ROW FOLLOWS tr_enroll_i
BEGIN
    IF NOT EXISTS (SELECT 1 FROM 教学班开放班级 o JOIN 学生 s ON s.班级编号=o.班级编号
                   WHERE o.教学班编号=NEW.教学班编号 AND s.学号=NEW.学号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该教学班未对你所在班级开放';
    END IF;
END$$

CREATE TRIGGER tr_enroll_class_u
BEFORE UPDATE ON 选课记录 FOR EACH ROW FOLLOWS tr_enroll_u
BEGIN
    IF OLD.退课时间 IS NOT NULL AND NEW.退课时间 IS NULL AND NOT EXISTS (
        SELECT 1 FROM 教学班开放班级 o JOIN 学生 s ON s.班级编号=o.班级编号
        WHERE o.教学班编号=NEW.教学班编号 AND s.学号=NEW.学号) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该教学班未对你所在班级开放';
    END IF;
END$$

DELIMITER ;

SET SESSION sql_safe_updates=@old_safe;
SELECT 教学班编号, 班号, 课程编号, 学期编号 FROM 教学班 ORDER BY 教学班编号;
